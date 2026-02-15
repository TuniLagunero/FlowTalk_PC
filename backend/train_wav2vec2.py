import os
import numpy as np
import pandas as pd
import librosa
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
from tqdm import tqdm
import transformers
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.utils.class_weight import compute_class_weight
import matplotlib.pyplot as plt
import torchaudio
import random

# --- PATHS ---
CLIPS_DIR = "data/clips/stuttering-clips/clips"
LABELS_CSV = "data/SEP-28k_labels.csv"
MODEL_PATH = "models/wav2vec2-stutter-best.pth"

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Using device: {DEVICE} {torch.cuda.get_device_name(0) if torch.cuda.is_available() else ''}")

# --- DATA AUGMENTATION ---
def augment_audio(y, sr):
    """Basic waveform augmentations"""
    choice = random.choice(["none", "pitch", "speed", "noise"])
    if choice == "pitch":
        return librosa.effects.pitch_shift(y, sr=sr, n_steps=random.uniform(-2, 2))
    elif choice == "speed":
        speed = random.uniform(0.9, 1.1)
        return librosa.effects.time_stretch(y, rate=speed)
    elif choice == "noise":
        noise = np.random.normal(0, 0.005, y.shape)
        return y + noise
    return y

def spec_augment(waveform, sr):
    """Apply SpecAugment on spectrogram"""
    spec = torchaudio.transforms.MelSpectrogram(sample_rate=sr)(torch.tensor(waveform))
    spec = torchaudio.transforms.FrequencyMasking(freq_mask_param=15)(spec)
    spec = torchaudio.transforms.TimeMasking(time_mask_param=35)(spec)
    return spec.mean(dim=0).numpy()  # collapse to 1D

# --- DATA LOADING ---
def load_audio_files(base_path, labels_path):
    df = pd.read_csv(labels_path)
    if "Name" not in df.columns:
        df["Name"] = df[df.columns[0:3]].apply(lambda x: "_".join(x.dropna().astype(str)), axis=1)

    df = df[(df.PoorAudioQuality == 0) & (df.Music == 0) & (df.NoSpeech == 0)]
    df["label"] = (df["NoStutteredWords"] > 0).astype(int)

    audio_files, labels = [], []
    for _, row in df.iterrows():
        filename = row["Name"] + ".wav"
        file_path = os.path.join(base_path, filename)
        if os.path.exists(file_path):
            audio_files.append(file_path)
            labels.append(row["label"])

    print(f"Found {len(audio_files)} audio files")
    return audio_files, labels

# --- FEATURE EXTRACTION ---
class Wav2VecFeatureExtractor:
    def __init__(self, model_name="facebook/wav2vec2-base", duration=3):
        self.processor = transformers.Wav2Vec2FeatureExtractor.from_pretrained(model_name)
        self.duration = duration

    def extract_features(self, file_path):
        try:
            y, sr = librosa.load(file_path, sr=16000, duration=self.duration)
            y = augment_audio(y, sr)
            if random.random() < 0.3:  # apply SpecAugment on 30% of samples
                y = spec_augment(y, sr)

            features = self.processor(y, sampling_rate=sr, return_tensors="pt").input_values
            return features.squeeze(0)
        except Exception as e:
            print(f"[Warning] Error processing {file_path}: {e}")
            return None

# --- MODEL ---
class Wav2VecClassifier(nn.Module):
    def __init__(self, hidden_dim=768, intermediate_dim=256, output_dim=2):
        super().__init__()
        self.wav2vec = transformers.Wav2Vec2Model.from_pretrained("facebook/wav2vec2-base")

        # Enable gradient checkpointing
        self.wav2vec.gradient_checkpointing_enable()

        # Freeze first 6 transformer layers
        for name, param in self.wav2vec.named_parameters():
            if any(name.startswith(f"encoder.layers.{i}") for i in range(6)):
                param.requires_grad = False

        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim, intermediate_dim),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(intermediate_dim, output_dim),
        )

    def forward(self, x):
        encoder_output = self.wav2vec(x).last_hidden_state
        pooled = encoder_output.mean(dim=1)
        return self.classifier(pooled)

# --- PREPARE DATA ---
def prepare_feature_vectors(audio_files, labels, max_length=32000):
    extractor = Wav2VecFeatureExtractor()
    features, targets = [], []

    for file_path, label in tqdm(zip(audio_files, labels), total=len(audio_files), desc="Extracting Features"):
        feat = extractor.extract_features(file_path)
        if feat is not None:
            if feat.size(0) < max_length:
                feat = torch.cat([feat, torch.zeros(max_length - feat.size(0))], dim=0)
            elif feat.size(0) > max_length:
                feat = feat[:max_length]
            features.append(feat)
            targets.append(label)

    return torch.stack(features), torch.tensor(targets)

# --- GPU Monitor ---
def log_gpu_usage():
    if torch.cuda.is_available():
        allocated = torch.cuda.memory_allocated(0) / 1024**2
        reserved = torch.cuda.memory_reserved(0) / 1024**2
        print(f"[GPU] Allocated: {allocated:.2f} MB | Reserved: {reserved:.2f} MB")

# --- TRAINING ---
def train_wav2vec_model(X, y, epochs=40, patience=5):
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y)
    train_loader = DataLoader(TensorDataset(X_train, y_train), batch_size=8, shuffle=True)
    test_loader = DataLoader(TensorDataset(X_test, y_test), batch_size=8)

    model = Wav2VecClassifier().to(DEVICE)

    # Compute class weights
    class_weights = compute_class_weight("balanced", classes=np.unique(y.numpy()), y=y.numpy())
    class_weights = torch.tensor(class_weights, dtype=torch.float).to(DEVICE)

    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=3e-5)

    num_training_steps = len(train_loader) * epochs
    lr_scheduler = transformers.get_scheduler(
        "linear", optimizer=optimizer,
        num_warmup_steps=int(0.1 * num_training_steps),
        num_training_steps=num_training_steps,
    )

    scaler = torch.cuda.amp.GradScaler(enabled=(DEVICE.type == "cuda"))

    best_acc, patience_counter = 0.0, 0
    train_losses, val_accuracies = [], []

    for epoch in range(epochs):
        model.train()
        epoch_loss = 0

        for batch_x, batch_y in tqdm(train_loader, desc=f"Epoch {epoch+1} [Train]"):
            batch_x, batch_y = batch_x.to(DEVICE), batch_y.to(DEVICE)
            optimizer.zero_grad()
            with torch.cuda.amp.autocast(enabled=(DEVICE.type == "cuda")):
                outputs = model(batch_x)
                loss = criterion(outputs, batch_y)

            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            lr_scheduler.step()

            epoch_loss += loss.item()

        train_losses.append(epoch_loss / len(train_loader))

        # Validation
        model.eval()
        y_true, y_pred = [], []
        with torch.no_grad():
            for batch_x, batch_y in tqdm(test_loader, desc=f"Epoch {epoch+1} [Val]"):
                batch_x, batch_y = batch_x.to(DEVICE), batch_y.to(DEVICE)
                outputs = model(batch_x)
                _, preds = torch.max(outputs, 1)
                y_true.extend(batch_y.cpu().numpy())
                y_pred.extend(preds.cpu().numpy())

        acc = accuracy_score(y_true, y_pred)
        val_accuracies.append(acc)
        print(f"Epoch {epoch+1}/{epochs}: Loss={train_losses[-1]:.4f}, ValAcc={acc:.4f}")
        log_gpu_usage()

        # Checkpointing
        if acc > best_acc:
            best_acc = acc
            patience_counter = 0
            torch.save(model.state_dict(), MODEL_PATH)
            print(f"[Best Model] New best acc {acc:.4f}, saved.")
        else:
            patience_counter += 1
            print(f"No improvement ({patience_counter}/{patience})")

        if patience_counter >= patience:
            print("Early stopping triggered.")
            break

    # Final metrics
    print("\nFinal Classification Report:")
    print(classification_report(y_true, y_pred, target_names=["No Stutter", "Stutter"]))
    print("Confusion Matrix:")
    print(confusion_matrix(y_true, y_pred))

    return model

# --- MAIN ---
def main():
    print("Loading Data")
    audio_files, labels = load_audio_files(CLIPS_DIR, LABELS_CSV)
    print(f"Total dataset: {len(audio_files)} samples")

    print("Extracting Features")
    X, y = prepare_feature_vectors(audio_files, labels)

    print("Training Model")
    train_wav2vec_model(X, y, epochs=40, patience=5)

if __name__ == "__main__":
    main()

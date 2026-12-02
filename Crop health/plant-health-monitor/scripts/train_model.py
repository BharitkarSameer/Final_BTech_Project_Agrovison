#!/usr/bin/env python3
"""
scripts/train_model.py
----------------------
Trains a deep learning MobileNetV2 transfer learning model for plant disease classification.
Workflow:
1. Loads preprocessed datasets (train, validation).
2. Applies data augmentation (flips, rotations, zoom, contrast).
3. Constructs MobileNetV2 with ImageNet pretrained weights.
4. Replaces classification head with custom dense layers, batch norm, and dropout.
5. Phase 1: Trains head with frozen base layers using Adam optimizer.
6. Phase 2: Fine-tunes selected top convolutional layers with lower learning rate.
7. Incorporates class weights to handle dataset class imbalance.
8. Implements EarlyStopping and ReduceLROnPlateau callbacks.
9. Evaluates and saves the best model in standard Keras format (.keras).
10. Exports class_labels.json, model_config.json, and model_version.json.
11. Generates training history curve plots.
"""

import os
import sys
from pathlib import Path

# Ensure KERAS_HOME points to workspace directory to prevent permission errors
BASE_DIR = Path(__file__).resolve().parent.parent
keras_cache_dir = BASE_DIR / ".keras"
keras_cache_dir.mkdir(parents=True, exist_ok=True)
os.environ["KERAS_HOME"] = str(keras_cache_dir)
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

import json
import time
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers, models, callbacks
from sklearn.utils.class_weight import compute_class_weight

IMAGE_SIZE = (224, 224)
BATCH_SIZE = 16
INITIAL_EPOCHS = 6
FINETUNE_EPOCHS = 6


def build_data_generators(data_dir: Path, batch_size: int = BATCH_SIZE):
    """
    Creates tf.data.Dataset pipelines for train and validation splits.
    Includes data augmentation in the training pipeline.
    """
    train_dir = data_dir / "processed" / "train"
    val_dir = data_dir / "processed" / "validation"

    if not train_dir.exists() or not val_dir.exists():
        raise FileNotFoundError(f"Processed datasets not found at {train_dir} and {val_dir}. Run preprocess_dataset.py first!")

    print(f"Loading training dataset from: {train_dir}")
    train_ds = tf.keras.utils.image_dataset_from_directory(
        train_dir,
        image_size=IMAGE_SIZE,
        batch_size=batch_size,
        label_mode="categorical",
        shuffle=True,
        seed=42
    )

    print(f"Loading validation dataset from: {val_dir}")
    val_ds = tf.keras.utils.image_dataset_from_directory(
        val_dir,
        image_size=IMAGE_SIZE,
        batch_size=batch_size,
        label_mode="categorical",
        shuffle=False
    )

    class_names = train_ds.class_names
    num_classes = len(class_names)
    print(f"Detected {num_classes} classes: {class_names}")

    # Data augmentation pipeline
    data_augmentation = keras.Sequential([
        layers.RandomFlip("horizontal_and_vertical"),
        layers.RandomRotation(0.15),
        layers.RandomZoom(0.1),
        layers.RandomContrast(0.1),
    ], name="data_augmentation")

    # MobileNetV2 preprocessing: scales pixels from [0, 255] to [-1, 1]
    preprocess_input = tf.keras.applications.mobilenet_v2.preprocess_input

    def augment_and_preprocess(images, labels):
        images = data_augmentation(images, training=True)
        images = preprocess_input(images)
        return images, labels

    def preprocess_val(images, labels):
        images = preprocess_input(images)
        return images, labels

    AUTOTUNE = tf.data.AUTOTUNE
    train_ds = train_ds.map(augment_and_preprocess, num_parallel_calls=AUTOTUNE).prefetch(AUTOTUNE)
    val_ds = val_ds.map(preprocess_val, num_parallel_calls=AUTOTUNE).prefetch(AUTOTUNE)

    return train_ds, val_ds, class_names


def calculate_class_weights(data_dir: Path, class_names: list):
    """Computes balanced class weights for training."""
    train_dir = data_dir / "processed" / "train"
    class_counts = []
    labels = []
    for idx, cls in enumerate(class_names):
        cls_dir = train_dir / cls
        count = len(list(cls_dir.glob("*.jpg")) + list(cls_dir.glob("*.jpeg")) + list(cls_dir.glob("*.png")))
        class_counts.append(count)
        labels.extend([idx] * count)

    if not labels:
        return None

    weights = compute_class_weight(
        class_weight="balanced",
        classes=np.unique(labels),
        y=np.array(labels)
    )
    class_weight_dict = {i: float(w) for i, w in enumerate(weights)}
    print(f"Computed class weights: {class_weight_dict}")
    return class_weight_dict


def build_plant_health_model(num_classes: int):
    """
    Constructs MobileNetV2 Transfer Learning Model with custom classification head.
    Base model initialized with pretrained ImageNet weights.
    """
    input_shape = (*IMAGE_SIZE, 3)
    base_model = tf.keras.applications.MobileNetV2(
        input_shape=input_shape,
        include_top=False,
        weights="imagenet"
    )

    # Freeze base model initially
    base_model.trainable = False

    inputs = keras.Input(shape=input_shape, name="input_image")
    x = base_model(inputs, training=False)
    x = layers.GlobalAveragePooling2D(name="global_avg_pool")(x)
    x = layers.BatchNormalization(name="batch_norm")(x)
    x = layers.Dense(256, activation="relu", name="dense_256")(x)
    x = layers.Dropout(0.4, name="dropout_0.4")(x)
    outputs = layers.Dense(num_classes, activation="softmax", name="predictions")(x)

    model = keras.Model(inputs=inputs, outputs=outputs, name="PlantHealth_MobileNetV2")

    return model, base_model


def plot_training_history(history_phase1, history_phase2, output_path: Path):
    """Generates and saves combined training accuracy and loss curves."""
    acc = history_phase1.history.get("accuracy", [])
    val_acc = history_phase1.history.get("val_accuracy", [])
    loss = history_phase1.history.get("loss", [])
    val_loss = history_phase1.history.get("val_loss", [])

    if history_phase2:
        acc.extend(history_phase2.history.get("accuracy", []))
        val_acc.extend(history_phase2.history.get("val_accuracy", []))
        loss.extend(history_phase2.history.get("loss", []))
        val_loss.extend(history_phase2.history.get("val_loss", []))

    epochs_range = range(1, len(acc) + 1)

    plt.figure(figsize=(12, 5))

    # Accuracy Plot
    plt.subplot(1, 2, 1)
    plt.plot(epochs_range, acc, label="Training Accuracy", color="#2e7d32", linewidth=2)
    plt.plot(epochs_range, val_acc, label="Validation Accuracy", color="#1565c0", linewidth=2, linestyle="--")
    if history_phase2:
        split_epoch = len(history_phase1.history.get("accuracy", []))
        plt.axvline(x=split_epoch, color="#f57c00", linestyle=":", label="Fine-Tuning Start")
    plt.title("Model Accuracy over Epochs", fontsize=12, fontweight="bold")
    plt.xlabel("Epoch")
    plt.ylabel("Accuracy")
    plt.ylim([0, 1.05])
    plt.legend(loc="lower right")
    plt.grid(True, alpha=0.3)

    # Loss Plot
    plt.subplot(1, 2, 2)
    plt.plot(epochs_range, loss, label="Training Loss", color="#c62828", linewidth=2)
    plt.plot(epochs_range, val_loss, label="Validation Loss", color="#ad1457", linewidth=2, linestyle="--")
    if history_phase2:
        split_epoch = len(history_phase1.history.get("loss", []))
        plt.axvline(x=split_epoch, color="#f57c00", linestyle=":", label="Fine-Tuning Start")
    plt.title("Model Loss over Epochs", fontsize=12, fontweight="bold")
    plt.xlabel("Epoch")
    plt.ylabel("Categorical Crossentropy Loss")
    plt.legend(loc="upper right")
    plt.grid(True, alpha=0.3)

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300)
    plt.close()
    print(f"Training history graph saved: {output_path}")


def train(data_dir: Path, artifacts_dir: Path, initial_epochs: int = INITIAL_EPOCHS, finetune_epochs: int = FINETUNE_EPOCHS):
    """Executes two-phase transfer learning training and fine-tuning."""
    print("=============================================================")
    print("      PLANT HEALTH MONITORING: CNN MODEL TRAINING            ")
    print("=============================================================")

    model_dir = artifacts_dir / "model"
    eval_dir = artifacts_dir / "evaluation"
    model_dir.mkdir(parents=True, exist_ok=True)
    eval_dir.mkdir(parents=True, exist_ok=True)

    # 1. Prepare Datasets
    train_ds, val_ds, class_names = build_data_generators(data_dir)
    num_classes = len(class_names)
    class_weights = calculate_class_weights(data_dir, class_names)

    # 2. Build Model
    model, base_model = build_plant_health_model(num_classes)
    model.summary()

    # 3. Phase 1: Train classification head
    print("\n--- PHASE 1: Training Classification Head (Frozen Base) ---")
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=1e-3),
        loss="categorical_crossentropy",
        metrics=["accuracy", keras.metrics.Precision(name="precision"), keras.metrics.Recall(name="recall")]
    )

    checkpoint_path = model_dir / "plant_health_best_weights.weights.h5"
    cb_phase1 = [
        callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True, verbose=1),
        callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2, min_lr=1e-6, verbose=1)
    ]

    history_p1 = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=initial_epochs,
        class_weight=class_weights,
        callbacks=cb_phase1,
        verbose=1
    )

    # 4. Phase 2: Fine-Tuning
    print("\n--- PHASE 2: Fine-Tuning Top Layers ---")
    base_model.trainable = True
    # Freeze the first 100 layers and unfreeze subsequent layers
    fine_tune_at = 100
    for layer in base_model.layers[:fine_tune_at]:
        layer.trainable = False

    print(f"Unfrozen layers from {fine_tune_at} onwards for fine-tuning.")
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=1e-4),  # Lower learning rate for fine tuning
        loss="categorical_crossentropy",
        metrics=["accuracy", keras.metrics.Precision(name="precision"), keras.metrics.Recall(name="recall")]
    )

    cb_phase2 = [
        callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True, verbose=1),
        callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2, min_lr=1e-7, verbose=1)
    ]

    history_p2 = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=finetune_epochs,
        class_weight=class_weights,
        callbacks=cb_phase2,
        verbose=1
    )

    # 5. Save Model and Configuration Artifacts
    model_save_path = model_dir / "plant_health_model.keras"
    print(f"\nSaving final trained model to: {model_save_path}")
    model.save(model_save_path)

    # Class labels
    class_labels_path = model_dir / "class_labels.json"
    with open(class_labels_path, "w") as f:
        json.dump({
            "classes": class_names,
            "num_classes": num_classes,
            "class_to_idx": {cls: i for i, cls in enumerate(class_names)},
            "idx_to_class": {i: cls for i, cls in enumerate(class_names)}
        }, f, indent=2)

    # Model configuration
    model_config_path = model_dir / "model_config.json"
    with open(model_config_path, "w") as f:
        json.dump({
            "model_name": "PlantHealth_MobileNetV2",
            "architecture": "MobileNetV2",
            "input_shape": [224, 224, 3],
            "num_classes": num_classes,
            "normalization": "mobilenet_v2.preprocess_input [-1, 1]",
            "confidence_threshold": 0.60,
            "initial_epochs": initial_epochs,
            "finetune_epochs": finetune_epochs,
            "fine_tune_at_layer": fine_tune_at,
            "saved_format": "keras"
        }, f, indent=2)

    # Model version metadata
    model_version_path = model_dir / "model_version.json"
    version_id = f"v1.0.0-{int(time.time())}"
    with open(model_version_path, "w") as f:
        json.dump({
            "version": version_id,
            "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "framework": f"TensorFlow {tf.__version__} / Keras {keras.__version__}",
            "architecture": "MobileNetV2 (ImageNet Pretrained Transfer Learning)",
            "classes_trained": num_classes,
            "status": "trained_and_validated"
        }, f, indent=2)

    # Training history graph
    history_graph_path = eval_dir / "training_history.png"
    plot_training_history(history_p1, history_p2, history_graph_path)

    print("\n=============================================================")
    print("             MODEL TRAINING SUCCESSFULLY COMPLETED           ")
    print("=============================================================")
    print(f"Model Artifact:    {model_save_path}")
    print(f"Class Labels:      {class_labels_path}")
    print(f"Configuration:     {model_config_path}")
    print(f"Version ID:        {version_id}")
    print(f"History Plot:      {history_graph_path}")
    print("=============================================================")

    return model, class_names


def main():
    parser = argparse.ArgumentParser(description="Train CNN model for plant disease classification.")
    parser.add_argument("--data-dir", type=str, default=None, help="Root path of data directory")
    parser.add_argument("--artifacts-dir", type=str, default=None, help="Root path for artifacts")
    parser.add_argument("--initial-epochs", type=int, default=INITIAL_EPOCHS, help="Phase 1 head training epochs")
    parser.add_argument("--finetune-epochs", type=int, default=FINETUNE_EPOCHS, help="Phase 2 fine-tuning epochs")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent.parent
    data_dir = Path(args.data_dir) if args.data_dir else base_dir / "data"
    artifacts_dir = Path(args.artifacts_dir) if args.artifacts_dir else base_dir / "artifacts"

    train(data_dir, artifacts_dir, args.initial_epochs, args.finetune_epochs)


if __name__ == "__main__":
    main()


#!/usr/bin/env python3
"""
scripts/evaluate_model.py
-------------------------
Evaluates the trained MobileNetV2 plant health model on the held-out test split
and generates comprehensive evaluation metrics:
1. Per-class Precision, Recall, and F1-score.
2. Overall Accuracy, Macro Average, and Weighted Average.
3. Confusion Matrix visualization (artifacts/evaluation/confusion_matrix.png).
4. Subgroup evaluation: Separate evaluation on real-world PlantDoc field images vs PlantVillage.
5. Confidence threshold calibration and Unknown/Unsupported handling.
6. Outputs:
   - artifacts/evaluation/classification_report.json
   - artifacts/evaluation/confusion_matrix.png
   - artifacts/evaluation/evaluation_summary.json
"""

import os
import sys
from pathlib import Path

# Workspace cache configuration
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
import seaborn as sns

import tensorflow as tf
from tensorflow import keras
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score

IMAGE_SIZE = (224, 224)


def load_test_dataset(test_dir: Path, class_names: list, batch_size: int = 16):
    """Loads and preprocesses test dataset for evaluation."""
    test_ds = tf.keras.utils.image_dataset_from_directory(
        test_dir,
        image_size=IMAGE_SIZE,
        batch_size=batch_size,
        label_mode="categorical",
        shuffle=False
    )

    preprocess_input = tf.keras.applications.mobilenet_v2.preprocess_input

    def preprocess(images, labels):
        images = preprocess_input(images)
        return images, labels

    AUTOTUNE = tf.data.AUTOTUNE
    test_ds = test_ds.map(preprocess, num_parallel_calls=AUTOTUNE)
    return test_ds


def plot_confusion_matrix(cm: np.ndarray, class_names: list, output_path: Path):
    """Generates and saves high-resolution confusion matrix heatmap."""
    plt.figure(figsize=(14, 12))
    # Normalize confusion matrix
    with np.errstate(divide="ignore", invalid="ignore"):
        cm_norm = cm.astype("float") / cm.sum(axis=1)[:, np.newaxis]
        cm_norm = np.nan_to_num(cm_norm)

    sns.heatmap(
        cm_norm,
        annot=True,
        fmt=".2f",
        cmap="YlGnBu",
        xticklabels=[c.replace("___", "\n") for c in class_names],
        yticklabels=[c.replace("___", "\n") for c in class_names],
        cbar_kws={"label": "Normalized Proportion"}
    )
    plt.title("Plant Health Model: Normalized Confusion Matrix (Test Split)", fontsize=14, fontweight="bold")
    plt.xlabel("Predicted Class", fontsize=12)
    plt.ylabel("True Class", fontsize=12)
    plt.xticks(rotation=45, ha="right", fontsize=9)
    plt.yticks(rotation=0, fontsize=9)
    plt.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300)
    plt.close()
    print(f"Confusion matrix plot saved: {output_path}")


def evaluate(data_dir: Path, artifacts_dir: Path):
    """Performs full test split evaluation, real-world subgroup analysis, and metric generation."""
    print("=============================================================")
    print("       PLANT HEALTH MONITORING: MODEL EVALUATION             ")
    print("=============================================================")

    model_path = artifacts_dir / "model" / "plant_health_model.keras"
    class_labels_path = artifacts_dir / "model" / "class_labels.json"
    eval_dir = artifacts_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)

    if not model_path.exists():
        raise FileNotFoundError(f"Trained model not found at {model_path}. Run train_model.py first!")

    if not class_labels_path.exists():
        raise FileNotFoundError(f"Class labels not found at {class_labels_path}!")

    with open(class_labels_path) as f:
        labels_meta = json.load(f)
    class_names = labels_meta["classes"]
    num_classes = len(class_names)

    print(f"Loading trained model: {model_path}")
    model = keras.models.load_model(model_path)

    test_dir = data_dir / "processed" / "test"
    if not test_dir.exists():
        raise FileNotFoundError(f"Test split directory not found at {test_dir}!")

    test_ds = load_test_dataset(test_dir, class_names)

    # Gather predictions and true labels
    y_true = []
    y_pred_probs = []

    print("\nRunning inference on held-out test split...")
    for images, labels in test_ds:
        preds = model.predict(images, verbose=0)
        y_pred_probs.extend(preds)
        y_true.extend(np.argmax(labels.numpy(), axis=1))

    y_true = np.array(y_true)
    y_pred_probs = np.array(y_pred_probs)
    y_pred = np.argmax(y_pred_probs, axis=1)
    max_confs = np.max(y_pred_probs, axis=1)

    # 1. Overall Metrics
    overall_acc = float(accuracy_score(y_true, y_pred))
    report_dict = classification_report(
        y_true,
        y_pred,
        target_names=class_names,
        output_dict=True,
        zero_division=0
    )

    print(f"\nOverall Test Accuracy: {overall_acc * 100:.2f}%")
    print(f"Macro F1-Score:        {report_dict.get('macro avg', {}).get('f1-score', 0):.4f}")
    print(f"Weighted F1-Score:     {report_dict.get('weighted avg', {}).get('f1-score', 0):.4f}")

    # 2. Confusion Matrix
    cm = confusion_matrix(y_true, y_pred, labels=range(num_classes))
    cm_path = eval_dir / "confusion_matrix.png"
    plot_confusion_matrix(cm, class_names, cm_path)

    # 3. Subgroup Analysis: Real-World Field Images (PlantDoc) vs Lab Images
    # Scan test directory files to identify sources
    plantdoc_indices = []
    plantvillage_indices = []
    idx_counter = 0
    for cls in class_names:
        cls_path = test_dir / cls
        if cls_path.exists():
            for f in sorted(list(cls_path.glob("*.jpg")) + list(cls_path.glob("*.jpeg")) + list(cls_path.glob("*.png"))):
                if "plantdoc" in f.name.lower():
                    plantdoc_indices.append(idx_counter)
                else:
                    plantvillage_indices.append(idx_counter)
                idx_counter += 1

    subgroup_analysis = {}
    if plantdoc_indices:
        pd_true = y_true[plantdoc_indices]
        pd_pred = y_pred[plantdoc_indices]
        pd_acc = float(accuracy_score(pd_true, pd_pred)) if len(pd_true) > 0 else 0.0
        subgroup_analysis["real_world_plantdoc"] = {
            "sample_count": len(plantdoc_indices),
            "accuracy": round(pd_acc, 4)
        }
        print(f"Real-World Field (PlantDoc) Accuracy: {pd_acc * 100:.2f}% ({len(plantdoc_indices)} samples)")

    if plantvillage_indices:
        pv_true = y_true[plantvillage_indices]
        pv_pred = y_pred[plantvillage_indices]
        pv_acc = float(accuracy_score(pv_true, pv_pred)) if len(pv_true) > 0 else 0.0
        subgroup_analysis["curated_plantvillage"] = {
            "sample_count": len(plantvillage_indices),
            "accuracy": round(pv_acc, 4)
        }
        print(f"PlantVillage Accuracy:               {pv_acc * 100:.2f}% ({len(plantvillage_indices)} samples)")

    # 4. Confidence Threshold & Unknown/Unsupported Analysis
    thresholds = [0.50, 0.60, 0.70, 0.80]
    threshold_stats = {}
    for th in thresholds:
        accepted_mask = max_confs >= th
        accepted_count = int(np.sum(accepted_mask))
        uncertain_count = int(len(max_confs) - accepted_count)
        acc_at_th = float(accuracy_score(y_true[accepted_mask], y_pred[accepted_mask])) if accepted_count > 0 else 0.0
        threshold_stats[str(th)] = {
            "accepted_samples": accepted_count,
            "uncertain_rejected_samples": uncertain_count,
            "accuracy_on_accepted": round(acc_at_th, 4)
        }

    # Save Classification Report
    report_path = eval_dir / "classification_report.json"
    with open(report_path, "w") as f:
        json.dump(report_dict, f, indent=2)

    # Save Evaluation Summary
    summary_path = eval_dir / "evaluation_summary.json"
    eval_summary = {
        "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model_path": str(model_path),
        "total_test_samples": len(y_true),
        "metrics": {
            "accuracy": round(overall_acc, 4),
            "macro_precision": round(report_dict.get("macro avg", {}).get("precision", 0), 4),
            "macro_recall": round(report_dict.get("macro avg", {}).get("recall", 0), 4),
            "macro_f1": round(report_dict.get("macro avg", {}).get("f1-score", 0), 4),
            "weighted_f1": round(report_dict.get("weighted avg", {}).get("f1-score", 0), 4)
        },
        "subgroup_analysis": subgroup_analysis,
        "confidence_threshold_analysis": threshold_stats,
        "recommended_confidence_threshold": 0.60
    }

    with open(summary_path, "w") as f:
        json.dump(eval_summary, f, indent=2)

    print("\n=============================================================")
    print("             EVALUATION REPORT SAVED SUCCESSFULLY            ")
    print("=============================================================")
    print(f"Classification Report: {report_path}")
    print(f"Confusion Matrix:      {cm_path}")
    print(f"Summary JSON:          {summary_path}")
    print("=============================================================")

    return eval_summary


def main():
    parser = argparse.ArgumentParser(description="Evaluate plant disease classification CNN.")
    parser.add_argument("--data-dir", type=str, default=None, help="Root path of data directory")
    parser.add_argument("--artifacts-dir", type=str, default=None, help="Root path for artifacts")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent.parent
    data_dir = Path(args.data_dir) if args.data_dir else base_dir / "data"
    artifacts_dir = Path(args.artifacts_dir) if args.artifacts_dir else base_dir / "artifacts"

    evaluate(data_dir, artifacts_dir)


if __name__ == "__main__":
    main()


from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split


def stratified_split(data, test_ratio=0.2, random_state=42):
    """
    Random (not chronological) split, stratified on the label so the train
    and test sets both keep roughly the dataset's real at-risk/not-at-risk
    ratio - unlike forecasting's chronological split, there's no "future
    leaking into the past" concern here, since each row is an independent
    facility/product/window snapshot, not a single continuous time series.
    """
    if not 0 < test_ratio < 1:
        raise ValueError("test_ratio must be between 0 and 1.")

    return train_test_split(
        data,
        test_size=test_ratio,
        random_state=random_state,
        stratify=data["at_risk"],
    )


def calculate_classification_metrics(actual, predicted_labels, predicted_probabilities):
    """Precision/recall/F1 (on hard 0/1 predictions) + ROC-AUC (on predicted probabilities)."""
    if len(actual) == 0:
        raise ValueError("Cannot calculate metrics for empty values.")

    return {
        "precision": float(precision_score(actual, predicted_labels, zero_division=0)),
        "recall": float(recall_score(actual, predicted_labels, zero_division=0)),
        "f1": float(f1_score(actual, predicted_labels, zero_division=0)),
        "roc_auc": float(roc_auc_score(actual, predicted_probabilities)),
    }

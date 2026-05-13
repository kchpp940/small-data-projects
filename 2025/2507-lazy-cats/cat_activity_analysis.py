from typing import List, Optional, Dict, Any, Tuple
import pandas as pd
import numpy as np


class ActivityNormalizer:
    BASE_ACTIVITIES = [
        "Active",
        "Lying",
        "Sitting",
        "Standing",
        "Grooming",
        "Littering",
        "Eating",
        "Scratching",
    ]

    OTHER_GROUP = ["Active", "Grooming", "Littering", "Eating", "Scratching"]
    REST_GROUP = ["Lying", "Sitting", "Standing"]

    def __init__(self, scale: float = 100.0, round_decimals: int = 1):
        self.scale = scale
        self.round_decimals = round_decimals

    def normalize_proportions(self, df: pd.DataFrame) -> pd.DataFrame:
        result = df.copy()
        prop_cols = [f"prop{act}" for act in self.BASE_ACTIVITIES]

        for col in prop_cols:
            if col in result.columns:
                result[col] = result[col].apply(
                    lambda x: round(x, self.round_decimals) * self.scale
                )

        if all(f"prop{act}" in result.columns for act in self.OTHER_GROUP):
            other_cols = [f"prop{act}" for act in self.OTHER_GROUP]
            result["propOther"] = result[other_cols].sum(axis=1)

        return result

    def get_proportion_columns(self, include_other: bool = True) -> List[str]:
        cols = [f"prop{act}" for act in self.BASE_ACTIVITIES]
        if include_other:
            cols.append("propOther")
        return cols

    def get_activity_labels(self, use_other_group: bool = True) -> List[str]:
        if use_other_group:
            return ["Other", "Standing", "Lying", "Sitting"]
        return self.BASE_ACTIVITIES.copy()

    def get_activity_values(
        self, row: pd.Series, use_other_group: bool = True
    ) -> List[float]:
        if use_other_group:
            return [
                row.get("propOther", 0),
                row.get("propStanding", 0),
                row.get("propLying", 0),
                row.get("propSitting", 0),
            ]
        return [row.get(f"prop{act}", 0) for act in self.BASE_ACTIVITIES]


class ActivityGrouper:
    GROUPING_FIELDS = {
        "season": "Season",
        "age": "Cat_Age",
        "sex": "Cat_Sex",
    }

    def __init__(self, activity_cols: Optional[List[str]] = None):
        self.activity_cols = activity_cols or [
            "propActive",
            "propLying",
            "propSitting",
            "propStanding",
            "propGrooming",
            "propLittering",
            "propEating",
            "propScratching",
            "propOther",
        ]

    def group_by(
        self,
        df: pd.DataFrame,
        group_by: str,
        agg_func: str = "mean",
    ) -> pd.DataFrame:
        if group_by not in self.GROUPING_FIELDS:
            raise ValueError(
                f"Unknown group_by: {group_by}. Valid options: {list(self.GROUPING_FIELDS.keys())}"
            )

        field = self.GROUPING_FIELDS[group_by]
        cols_to_use = [c for c in self.activity_cols if c in df.columns]

        if agg_func == "mean":
            return df.groupby(field)[cols_to_use].mean().round(2)
        elif agg_func == "median":
            return df.groupby(field)[cols_to_use].median().round(2)
        elif agg_func == "sum":
            return df.groupby(field)[cols_to_use].sum().round(2)
        else:
            raise ValueError(f"Unknown agg_func: {agg_func}")

    def group_by_season(self, df: pd.DataFrame, agg_func: str = "mean") -> pd.DataFrame:
        return self.group_by(df, "season", agg_func)

    def group_by_age(self, df: pd.DataFrame, agg_func: str = "mean") -> pd.DataFrame:
        return self.group_by(df, "age", agg_func)

    def group_by_sex(self, df: pd.DataFrame, agg_func: str = "mean") -> pd.DataFrame:
        return self.group_by(df, "sex", agg_func)

    def multi_group(
        self,
        df: pd.DataFrame,
        groups: List[str],
        agg_func: str = "mean",
    ) -> pd.DataFrame:
        fields = [self.GROUPING_FIELDS[g] for g in groups if g in self.GROUPING_FIELDS]
        if not fields:
            raise ValueError("No valid grouping fields provided")

        cols_to_use = [c for c in self.activity_cols if c in df.columns]

        if agg_func == "mean":
            return df.groupby(fields)[cols_to_use].mean().round(2)
        elif agg_func == "median":
            return df.groupby(fields)[cols_to_use].median().round(2)
        elif agg_func == "sum":
            return df.groupby(fields)[cols_to_use].sum().round(2)
        else:
            raise ValueError(f"Unknown agg_func: {agg_func}")


class DifferenceCalculator:
    def __init__(self, activity_cols: Optional[List[str]] = None):
        self.activity_cols = activity_cols or [
            "propActive",
            "propLying",
            "propSitting",
            "propStanding",
            "propGrooming",
            "propLittering",
            "propEating",
            "propScratching",
            "propOther",
        ]

    def calculate_difference(
        self,
        group_a: pd.Series,
        group_b: pd.Series,
        col_labels: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        cols = col_labels or self.activity_cols
        diff_data = []

        for col in cols:
            if col in group_a.index and col in group_b.index:
                a_val = group_a[col]
                b_val = group_b[col]
                diff_data.append(
                    {
                        "Activity": col,
                        "Group_A": a_val,
                        "Group_B": b_val,
                        "Difference": round(a_val - b_val, 2),
                        "Difference_Pct": round((a_val - b_val) / b_val * 100, 2)
                        if b_val != 0
                        else None,
                    }
                )

        return pd.DataFrame(diff_data)

    def calculate_pairwise_differences(
        self,
        grouped_df: pd.DataFrame,
        col_labels: Optional[List[str]] = None,
    ) -> Dict[str, pd.DataFrame]:
        results = {}
        groups = list(grouped_df.index)

        for i, group_a in enumerate(groups):
            for j, group_b in enumerate(groups):
                if i < j:
                    key = f"{group_a}_vs_{group_b}"
                    results[key] = self.calculate_difference(
                        grouped_df.loc[group_a],
                        grouped_df.loc[group_b],
                        col_labels,
                    )

        return results

    def create_summary_table(
        self,
        grouped_df: pd.DataFrame,
        activity_labels: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        cols = activity_labels or [
            c for c in self.activity_cols if c in grouped_df.columns
        ]

        summary = grouped_df[cols].copy()
        summary["Max_Activity"] = summary[cols].idxmax(axis=1)
        summary["Max_Value"] = summary[cols].max(axis=1).round(2)
        summary["Min_Activity"] = summary[cols].idxmin(axis=1)
        summary["Min_Value"] = summary[cols].min(axis=1).round(2)

        return summary


def create_activity_pipeline(
    df: pd.DataFrame,
    normalize: bool = True,
    group_by: Optional[str] = None,
    agg_func: str = "mean",
    include_differences: bool = False,
) -> Dict[str, Any]:
    pipeline_result = {"raw_data": df}

    normalizer = ActivityNormalizer()
    if normalize:
        normalized_df = normalizer.normalize_proportions(df)
        pipeline_result["normalized_data"] = normalized_df
    else:
        normalized_df = df

    if group_by:
        grouper = ActivityGrouper()
        grouped = grouper.group_by(normalized_df, group_by, agg_func)
        pipeline_result["grouped_data"] = grouped

        if include_differences:
            calculator = DifferenceCalculator()
            pipeline_result["pairwise_differences"] = calculator.calculate_pairwise_differences(
                grouped
            )
            pipeline_result["summary_table"] = calculator.create_summary_table(grouped)

    return pipeline_result


def filter_cat(
    df: pd.DataFrame,
    cat_id: Optional[str] = None,
    season: Optional[str] = None,
) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)

    if cat_id is not None:
        mask = mask & (df["Cat_id"] == cat_id)
    if season is not None:
        mask = mask & (df["Season"] == season)

    return df[mask].copy()

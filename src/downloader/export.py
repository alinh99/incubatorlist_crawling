import json
import logging
from pathlib import Path
import pandas as pd


def load_existing_dataset(output_dir: Path, filename: str) -> pd.DataFrame:
    """Loads existing exported data from Parquet, CSV, or JSON if available."""
    parquet_file = output_dir / f"{filename}.parquet"
    csv_file = output_dir / f"{filename}.csv"
    json_file = output_dir / f"{filename}.json"

    if parquet_file.exists():
        try:
            logging.info(f"Restoring existing dataset from {parquet_file}")
            return pd.read_parquet(parquet_file)
        except Exception as e:
            logging.warning(f"Could not read existing Parquet file: {e}")

    if csv_file.exists():
        try:
            logging.info(f"Restoring existing dataset from {csv_file}")
            return pd.read_csv(csv_file)
        except Exception as e:
            logging.warning(f"Could not read existing CSV file: {e}")

    if json_file.exists():
        try:
            logging.info(f"Restoring existing dataset from {json_file}")
            return pd.read_json(json_file)
        except Exception as e:
            logging.warning(f"Could not read existing JSON file: {e}")

    return pd.DataFrame()


def _prepare_df_for_parquet(df: pd.DataFrame) -> pd.DataFrame:
    """Sanitizes DataFrame columns so PyArrow can write to Parquet without type errors."""
    df_parquet = df.copy()
    for col in df_parquet.columns:
        sample = df_parquet[col].dropna().first_valid_index()
        if sample is not None:
            val = df_parquet[col].loc[sample]
            if isinstance(val, (list, dict)):
                df_parquet[col] = df_parquet[col].apply(
                    lambda x: json.dumps(x) if isinstance(x, (list, dict)) else str(x) if pd.notna(x) else ""
                )
            elif df_parquet[col].dtype == "object":
                df_parquet[col] = df_parquet[col].astype(str)
    return df_parquet


def export_data(new_data: list, output_dir: Path, filename: str = "crawled_dataset", formats: list = None):
    if not formats:
        formats = ["json", "csv", "parquet"]

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load existing exported data
    existing_df = load_existing_dataset(output_dir, filename)

    # 2. Load newly scraped records
    new_df = pd.DataFrame(new_data) if new_data else pd.DataFrame()

    if existing_df.empty and new_df.empty:
        logging.warning("No data found to export.")
        return

    # 3. Combine both existing + new data, deduplicating on 'url'
    combined_df = pd.concat([existing_df, new_df], ignore_index=True)
    if "url" in combined_df.columns:
        combined_df = combined_df.drop_duplicates(subset=["url"], keep="last")

    logging.info(f"Total unique records to export: {len(combined_df)}")

    # 4. Export across formats
    for fmt in formats:
        fmt_clean = fmt.lower().strip()
        export_path = output_dir / f"{filename}.{fmt_clean}"

        try:
            if fmt_clean == "json":
                combined_df.to_json(export_path, orient="records", indent=2, force_ascii=False)
            elif fmt_clean == "csv":
                combined_df.to_csv(export_path, index=False, encoding="utf-8-sig")
            elif fmt_clean == "parquet":
                df_parquet = _prepare_df_for_parquet(combined_df)
                df_parquet.to_parquet(export_path, index=False, engine="pyarrow")
            else:
                logging.warning(f"Unsupported export format: {fmt_clean}")
                continue

            logging.info(f"Exported {len(combined_df)} records to {export_path}")
        except Exception as e:
            logging.error(f"Failed to export {fmt_clean}: {e}")
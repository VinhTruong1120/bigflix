#!/usr/bin/env python3
import time
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


def main():
    t0 = time.time()
    project_root = Path(__file__).resolve().parents[2]
    raw_dir = project_root / "bigdata" / "data" / "raw" / "ml-25m"
    processed_dir = project_root / "bigdata" / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    ratings_csv = raw_dir / "ratings.csv"
    movies_csv = raw_dir / "movies.csv"
    links_csv = raw_dir / "links.csv"

    out_ratings = processed_dir / "ratings.parquet"
    out_movies = processed_dir / "movies.parquet"
    out_stats = processed_dir / "movie_stats.parquet"
    out_catalog = processed_dir / "catalog.csv"

    print("[1/4] Processing ratings.csv in chunks of 2,000,000 rows...")
    t_ratings_start = time.time()

    ratings_schema = pa.schema([
        ("userId", pa.int32()),
        ("movieId", pa.int32()),
        ("rating", pa.float32()),
        ("timestamp", pa.int64()),
    ])

    if out_ratings.exists():
        out_ratings.unlink()

    stats_count = {}
    stats_sum = {}
    total_rows = 0

    writer = pq.ParquetWriter(out_ratings, schema=ratings_schema, compression="snappy")
    try:
        chunk_iter = pd.read_csv(
            ratings_csv,
            chunksize=2_000_000,
            dtype={
                "userId": "int32",
                "movieId": "int32",
                "rating": "float32",
                "timestamp": "int64",
            },
        )
        for idx, chunk in enumerate(chunk_iter, start=1):
            table = pa.Table.from_pandas(chunk, schema=ratings_schema, preserve_index=False)
            writer.write_table(table)
            total_rows += len(chunk)

            # Aggregate rating count and sum per movieId in chunk
            grp = chunk.groupby("movieId", sort=False)["rating"].agg(["count", "sum"])
            for mid, row in grp.iterrows():
                mid_int = int(mid)
                stats_count[mid_int] = stats_count.get(mid_int, 0) + int(row["count"])
                stats_sum[mid_int] = stats_sum.get(mid_int, 0.0) + float(row["sum"])

            print(f"  Chunk {idx}: wrote {len(chunk):,} rows (cumulative: {total_rows:,})")
    finally:
        writer.close()

    print(f"Finished ratings.parquet ({total_rows:,} rows) in {time.time() - t_ratings_start:.2f}s")

    print("[2/4] Building movie_stats.parquet...")
    t_stats_start = time.time()
    mids = sorted(stats_count.keys())
    stats_df = pd.DataFrame({
        "movieId": pd.Series(mids, dtype="int32"),
        "n_ratings": pd.Series([stats_count[m] for m in mids], dtype="int64"),
        "avg_rating": pd.Series([stats_sum[m] / stats_count[m] for m in mids], dtype="float64"),
    })
    stats_table = pa.Table.from_pandas(stats_df, preserve_index=False)
    pq.write_table(stats_table, out_stats, compression="snappy")
    print(f"Finished movie_stats.parquet ({len(stats_df):,} movies) in {time.time() - t_stats_start:.2f}s")

    print("[3/4] Building movies.parquet...")
    t_movies_start = time.time()
    movies_df = pd.read_csv(movies_csv, dtype={"movieId": "int32", "title": "string", "genres": "string"})
    links_df = pd.read_csv(links_csv, dtype={"movieId": "int32", "imdbId": "string", "tmdbId": "Int64"})

    movies_df = movies_df.merge(links_df[["movieId", "tmdbId", "imdbId"]], on="movieId", how="left")
    movies_df["year"] = (
        movies_df["title"]
        .str.extract(r"\((\d{4})\)\s*$", expand=False)
        .astype("Int32")
    )
    movies_df["genres_str"] = movies_df["genres"].fillna("(no genres listed)")
    movies_df["genres"] = movies_df["genres_str"].apply(
        lambda s: [] if s == "(no genres listed)" or not s else s.split("|")
    )

    movies_out_df = movies_df[[
        "movieId",
        "title",
        "year",
        "genres",
        "genres_str",
        "tmdbId",
        "imdbId",
    ]]

    movies_schema = pa.schema([
        ("movieId", pa.int32()),
        ("title", pa.string()),
        ("year", pa.int32()),
        ("genres", pa.list_(pa.string())),
        ("genres_str", pa.string()),
        ("tmdbId", pa.int64()),
        ("imdbId", pa.string()),
    ])
    movies_table = pa.Table.from_pandas(movies_out_df, schema=movies_schema, preserve_index=False)
    pq.write_table(movies_table, out_movies, compression="snappy")
    print(f"Finished movies.parquet ({len(movies_out_df):,} movies) in {time.time() - t_movies_start:.2f}s")

    print("[4/4] Building catalog.csv...")
    t_cat_start = time.time()
    merged = movies_out_df.merge(stats_df, on="movieId", how="inner")
    filtered = merged[
        merged["year"].notna()
        & (merged["year"] >= 1980)
        & merged["tmdbId"].notna()
        & merged["genres_str"].notna()
        & (merged["genres_str"] != "(no genres listed)")
    ].copy()

    filtered = filtered.sort_values(
        by=["n_ratings", "avg_rating", "movieId"],
        ascending=[False, False, True],
    ).head(5000)

    filtered["year"] = filtered["year"].astype("int64")
    filtered["tmdbId"] = filtered["tmdbId"].astype("int64")

    catalog_cols = ["movieId", "title", "year", "genres_str", "tmdbId", "n_ratings", "avg_rating"]
    filtered[catalog_cols].to_csv(out_catalog, index=False)
    print(f"Finished catalog.csv ({len(filtered):,} movies) in {time.time() - t_cat_start:.2f}s")

    # Top 10 genres across movies.parquet
    genre_counts = (
        movies_out_df["genres"]
        .explode()
        .dropna()
        .value_counts()
        .head(10)
    )
    print("\n=== Top 10 Genres by Movie Count (movies.parquet) ===")
    for rank, (genre, count) in enumerate(genre_counts.items(), start=1):
        print(f"{rank:2d}. {genre}: {count:,}")

    print(f"\nTotal prepare_movielens.py elapsed time: {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()

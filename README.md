# Airbnb Listing Ranking from Review Text

A two-stage framework that ranks Airbnb listings using the **content of their guest
reviews**, rather than the star rating alone. A TextCNN + BiLSTM model reads each
review and predicts a satisfaction score; those per-review scores are then aggregated
to the listing level and combined with rating, review volume, and score stability to
produce a final ranking. The learned ranking is compared against a conventional
"sort by average rating" baseline.

> Course project for UCL ELEC0149 (Introduction to Machine Learning). The trained
> model, generated predictions, and figures in `results/` are reproducible end-to-end
> from `src/train_listing_ranker.py` with a fixed random seed.

---

## Motivation

Average star ratings are a weak ranking signal on platforms where almost every
listing sits near 5.0 — they don't distinguish a listing with 5 reviews from one with
150, and they ignore what guests actually wrote. This project treats the review text
as the primary signal: it learns a per-review quality score and folds review volume
and consistency into the final ranking so that well-evidenced, reliably-good listings
rise to the top.

## Two-stage framework

**Stage 1 — Review-level scoring (intermediate task).**
Each review is cleaned, tokenised, and passed through the encoder below to predict a
normalised satisfaction score in `[0, 1]`, mapped back to the 1–5 rating scale. Trained
as a regression against the guest's own star rating.

**Stage 2 — Listing-level ranking (main task).**
Per-review predictions are aggregated per listing into: mean predicted score, average
rating, **stability** (inverse of score variance), and a review-count **confidence**
factor. These combine into a `final_score` used to rank listings, which is then
benchmarked against an average-rating baseline over the top-K.

## Model architecture

Embedding (128-d) → **BiLSTM** (hidden 128, bidirectional) → multi-kernel **Conv1d**
(kernel sizes 3/4/5, 64 filters each) with max-pooling, concatenated with average- and
max-pooling over the BiLSTM outputs → fully-connected regression head → sigmoid.

![Model architecture](report/figures/model_topology.png)

BiLSTM captures contextual meaning across the review (e.g. contrastive sentences like
"location is great but the room is small"), while the CNN captures local key-phrase
patterns; the two are complementary.

## Data

London Airbnb reviews collected via the public Airbnb web API
(`src/scrape_london_airbnb.py`). The training set (`data/step1_review_dataset.jsonl`)
contains **8,204 reviews across 276 listings**. The rating distribution is heavily
skewed — 7,870 of 8,204 reviews are 5.0 — which is exactly the setting where a plain
average-rating ranking breaks down. Data is split **by `listing_id`** (not by review)
so no listing appears in both train and test: 6,059 / 1,353 / 792 reviews for
train / val / test.

## Results

Trained on CPU, early-stopping on validation MAE (seed = 42).

**Review-level (test set):**

| Metric | Value |
|---|---|
| MAE  | 0.039 |
| RMSE | 0.244 |
| R²   | −0.027 |

The very low MAE reflects that most reviews are 5.0 and the model predicts close to
that; the higher RMSE and near-zero R² come from the handful of low-rating reviews,
whose signal is hard to recover from such an imbalanced set. This is an honest
limitation of the dataset, not a bug — it's discussed in the report.

**Listing-level ranking (Top-10, model vs. average-rating baseline):**

| | Model | Baseline |
|---|---|---|
| Avg rating | 5.00 | 5.00 |
| Avg review count | **105.5** | 73.5 |
| Stability | 1.00 | 1.00 |

Both methods keep the top-10 at ~5.0 average rating, but the learned ranking surfaces
listings with **substantially more reviews** (105 vs 74 on average) — i.e. listings
whose high quality is backed by far more evidence — without sacrificing rating or
consistency.

<p align="center">
  <img src="results/figures/training_curve.png" width="45%">
  <img src="results/figures/true_vs_pred.png" width="45%"><br>
  <img src="results/figures/top10_listings.png" width="45%">
  <img src="results/figures/model_vs_baseline_topk.png" width="45%">
</p>

## Repository structure

```
airbnb-listing-ranking/
├── src/
│   ├── train_listing_ranker.py     # end-to-end pipeline: train → predict → rank → evaluate
│   └── scrape_london_airbnb.py     # data collection (Airbnb public web API)
├── data/
│   └── step1_review_dataset.jsonl  # input reviews (listing_id, review_id, text, rating, date)
├── results/                        # reproducible outputs of train_listing_ranker.py
│   ├── model/                      # trained weights (.pt) + vocabulary (vocab.joblib)
│   ├── metrics/                    # summary/ranking metrics, training history & config
│   ├── predictions/                # review scores, listing scores, top-K listings, error analysis
│   ├── figures/                    # training curve, true-vs-pred, ranking plots
│   └── training.log
├── report/
│   ├── final_report.pdf            # full write-up (student numbers redacted)
│   └── figures/
├── requirements.txt
└── LICENSE
```

## Reproducing the results

```bash
pip install -r requirements.txt

# Train, predict, rank, and evaluate. Regenerates everything under results/.
python src/train_listing_ranker.py
```

Paths are configurable via environment variables:

```bash
DATA_PATH=data/step1_review_dataset.jsonl OUTPUT_DIR=results python src/train_listing_ranker.py
```

`DATA_PATH` accepts either a `.jsonl` file or a `.zip` containing
`step1_review_dataset.jsonl`.

Re-collecting data (optional) needs Airbnb's public web API key, passed via an
environment variable so nothing sensitive is committed:

```bash
export AIRBNB_API_KEY="..."   # the key the public airbnb.com site uses
python src/scrape_london_airbnb.py
```

## Notes

- The review dataset is included for reproducibility. Review text is public Airbnb
  content collected for academic coursework; please respect Airbnb's Terms of Service
  if you reuse it.
- Results are deterministic for the committed seed; minor numerical drift across
  hardware/library versions is normal.

## License

MIT — see [LICENSE](LICENSE). Remember to add your name to the copyright line.

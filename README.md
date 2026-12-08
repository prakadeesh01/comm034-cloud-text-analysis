# comm034-cloud-text-analysis

COMM034 Cloud Computing coursework (University of Surrey, 2026/27): a serverless, event-driven text analysis service on Google Cloud. Users upload text files to a Flask web app, the files are analysed in parallel by a Cloud Function, results are cached in Firestore by SHA-256 content hash, and an hourly (or on-demand) pipeline moves the cached metadata into BigQuery for a live reporting page. The whole system is deployed and torn down with Terraform.

## Architecture

```mermaid
flowchart LR
    U[User browser] -->|upload files / view report| GW[Flask gateway<br/>Cloud Run, public]
    GW -->|SHA-256 lookup / write| FS[(Firestore<br/>analyses, requests)]
    GW -->|store uploads/sha.txt| GCS[(Cloud Storage<br/>data bucket)]
    GW -->|ID token, 1 call per file,<br/>up to 4 in parallel| AF[text-analysis<br/>Cloud Function, private]
    AF -->|read object| GCS
    SCH[Cloud Scheduler<br/>hourly, OIDC] -->|trigger=scheduler| PF[warehouse-pipeline<br/>Cloud Function, private]
    GW -->|Run pipeline now<br/>trigger=manual| PF
    PF -->|new docs since watermark| FS
    PF -->|batch load jobs| BQ[(BigQuery<br/>text_analysis)]
    GW -->|8 report queries in parallel| BQ
```

| Component | Service | Role |
|---|---|---|
| `app/` | Cloud Run (`flask-gateway`) | Upload form, results page, `/report` page, cache lookup, parallel fan-out |
| `function/` | Cloud Functions gen2 (`text-analysis`) | The three A1 analyses on one file |
| `pipeline/` | Cloud Functions gen2 (`warehouse-pipeline`) | Incremental Firestore to BigQuery load |
| `terraform/` | Terraform | Everything above, plus storage, database, warehouse, scheduler and IAM |

## How it maps to the brief

| Task | Where | Summary |
|---|---|---|
| A1 Analyse a text file | `function/analysis.py` | Top 50 words, top 30 sentence start words, mean / median / population std of sentence lengths; sentence splitter validated against NLTK punkt (mean F1 0.960 over 14 novels) |
| A2 Deploy with an event-driven trigger | `function/main.py` | HTTP endpoint; the JSON `analyses` list selects any combination of the three analyses, and only those are computed |
| A3 Multiple files in parallel | `app/app.py` | Multi-file upload; a thread pool sends one function call per file (up to 4 at once) and the results page shows a comparison table plus per-file and total timings |
| A4 SHA-256 cache | `app/app.py` | `hashlib.sha256(bytes)` is the Firestore document ID; hits skip the upload and the function call; each file is shown as *cached* or *analysed* |
| A5 Warehouse pipeline and report | `pipeline/main.py`, `app/warehouse.py` | Incremental load by `MAX(created_at)` watermark; hourly Cloud Scheduler job plus a manual button; `/report` shows live BigQuery statistics |
| A6 Terraform | `terraform/` | Six modules, parameterised by project and region; one `terraform apply` builds everything and `terraform destroy` removes it |
| A7 Cost | (report) | Scale-to-zero everywhere, instance caps, free batch loads, partitioned tables, image cleanup policy |

## Repository layout

```
app/                    Flask gateway (Cloud Run container)
  app.py                routes, cache lookup, parallel analysis, pipeline trigger
  warehouse.py          BigQuery report queries (run in parallel)
  templates/            index, results, report pages
  Dockerfile            gunicorn, 2 threads per instance
function/               text-analysis Cloud Function
  analysis.py           A1 algorithms
  main.py               HTTP entry point (analyse_text)
pipeline/               warehouse-pipeline Cloud Function
  main.py               incremental Firestore to BigQuery load (run_pipeline)
scripts/
  check_splitter.py     local check of the sentence splitter against NLTK punkt
  splitter_results.txt  latest output of that check
  fetch_usage.sh        hourly Cloud Monitoring usage, saved to usage/ (A7)
  summarise_usage.py    daily totals per service from those downloads (A7)
  bq_bytes_billed.sql   BigQuery bytes billed per day and caller (A7)
terraform/
  main.tf               APIs, module wiring, cross-module IAM
  variables.tf          project_id, region, pipeline_schedule
  outputs.tf            URLs, bucket and dataset names
  modules/
    storage/            data and source buckets
    firestore/          (default) Firestore database, native mode
    bigquery/           text_analysis dataset: files, requests, pipeline_runs
    cloud_function/     reusable gen2 function + its own service account
    pipeline/           pipeline function (uses cloud_function) + IAM + scheduler
    gateway/            Artifact Registry, image build, Cloud Run, IAM
```

## Data model

**Firestore**

| Collection | Document ID | Fields |
|---|---|---|
| `analyses` | SHA-256 of the file bytes | `sha256`, `filename`, `size_bytes`, `results_json`, `created_at` |
| `requests` | auto ID | `sha256`, `filename`, `cache_hit`, `duration_ms`, `created_at` |

Results are stored as a JSON string because Firestore does not allow arrays nested inside arrays.

**BigQuery (`text_analysis`)**

| Table | Grain | Notes |
|---|---|---|
| `files` | one row per unique file content | Sentence statistics as columns; `top_words` and `sentence_starts` as repeated records; partitioned by day on `created_at` |
| `requests` | one row per file per upload | Partitioned by day on `created_at` |
| `pipeline_runs` | one row per pipeline run | `trigger` is `scheduler` or `manual` |

## Deploy

Prerequisites: a GCP project with billing, the `gcloud` CLI (logged in with `gcloud auth login` and `gcloud auth application-default login`) and Terraform 1.5 or later.

```bash
cd terraform
# set your project in terraform.tfvars:
#   project_id = "your-project-id"
#   region     = "europe-west2"
terraform init
terraform apply
```

`terraform apply` enables the APIs, creates all resources, builds the gateway image with Cloud Build and deploys both functions. The gateway image tag is a hash of the files in `app/`, so later applies rebuild and redeploy only when the app code changes; the functions redeploy only when their source zip changes.

Useful outputs:

```bash
terraform output gateway_url    # open this in a browser
terraform output pipeline_url
```

Optional variable: `pipeline_schedule` (cron, Europe/London, default `0 * * * *`), set in `terraform.tfvars` or with `-var`.

## Try it

1. Open `gateway_url`, upload a few `.txt` files and tick the analyses you want. Each file shows **analysed** with its time, and a comparison table lines the files up side by side.
2. Upload the same files again: each shows **cached** and returns in tens of milliseconds. A renamed copy of a file is also a cache hit, because the hash is of the content, not the name.
3. Open **Report** and click **Run pipeline now** to load the new records into BigQuery; the statistics update immediately.

Command-line checks:

```bash
# manual pipeline run (the function is private, so send an ID token)
curl -s -X POST "$(terraform -chdir=terraform output -raw pipeline_url)" \
  -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  -H "Content-Type: application/json" -d '{"trigger":"manual"}'

# force the scheduled job now
gcloud scheduler jobs run warehouse-pipeline-schedule --location europe-west2

# pipeline history
bq query --use_legacy_sql=false \
  'SELECT run_at, trigger, files_loaded, requests_loaded, status
   FROM `PROJECT_ID.text_analysis.pipeline_runs` ORDER BY run_at DESC'
```

A second manual run straight after the first loads 0 files and 0 requests, which shows the transfer is incremental.

## Checking the sentence splitter

`scripts/check_splitter.py` compares the A1 sentence splitter with NLTK's punkt splitter on a folder of text files. For each file it prints both sentence counts and the precision, recall and F1 of the splitter's sentence boundaries, plus the mean over all files, and saves the table to `scripts/splitter_results.txt`. It runs locally and is not deployed.

```bash
pip install nltk
# put the module's sample texts in SampleTexts/ (git-ignored)
python scripts/check_splitter.py SampleTexts
```

On the 14 module sample novels the mean is precision 0.970, recall 0.951 and F1 0.960. Most disagreements are deliberate: punkt splits after `?` or `!` even when a lowercase dialogue tag follows (`"No!" said the nurse.`), which the splitter keeps as one sentence.

## Design notes

- **Text analysis:** words are lowercase runs of letters in any alphabet; a sentence ends at `.`, `!` or `?` (including any closing quotes, brackets or emphasis marks such as `_`) before a capital letter or digit, and always at a paragraph break; titles such as Mr. and initials such as J. do not end a sentence. Only the selected analyses are computed, and the text is split into sentences once.
- **Security:** both functions are private. The gateway and Cloud Scheduler call them with Google-signed OIDC ID tokens, and only their own service accounts hold `run.invoker`. Each service has a dedicated service account with only the roles it needs (for example the gateway may create bucket objects but not read them, and may read the warehouse but not write it). No service account keys exist.
- **Capacity caps (cost limits):** the analysis function is capped at 4 instances to match the 4 upload threads; the gateway at 2 instances with 2 requests each; the pipeline at 1 instance, so scheduled and manual runs never overlap. Everything scales to zero when idle.
- **Incremental pipeline:** both Firestore collections are append-only, so each run loads only documents newer than the newest row already in BigQuery. Loads use batch load jobs, which are free, rather than streaming inserts.
- **Report queries:** eight queries run in parallel, so the page takes about as long as one query. The per-day query filters on the partition column, so BigQuery scans only recent partitions.
- **Image hygiene:** an Artifact Registry cleanup policy keeps the 5 newest gateway images and deletes older ones.

## Tear down

```bash
cd terraform
terraform destroy
```

All resources created by Terraform are removed, including the bucket contents, the Firestore database and the BigQuery dataset. Enabled APIs are left on (`disable_on_destroy = false`).

Some resources are created by Google's own tooling during builds and are **not** in Terraform state: the Cloud Build buckets (`<project-number>-global-cloudbuild-logs`, `<project-id>_cloudbuild`), the Cloud Functions source bucket (`gcf-v2-sources-...`), the `gcf-artifacts` Artifact Registry repository, and the default compute and App Engine service accounts. They cost little or nothing and are reused on the next apply; deleting the project removes them.

After a destroy, Firestore may need a few minutes before the `(default)` database can be created again; if `terraform apply` fails on Firestore, wait and re-run it.

## Development history

The system was built in stages, one commit (or small group of commits) per stage:

| Stage | Brief task | Content |
|---|---|---|
| 1 | - | Hello-world function and Flask gateway |
| 2 | A6 | Modular Terraform skeleton: APIs, storage, reusable function module |
| 3 | A6 | Gateway on Cloud Run via Terraform; ID-token auth; hash-tagged image deploys |
| T3 | A1, A2 | Text analyses in the function, selectable by an analyses list |
| T4 | A3 | Multi-file upload with parallel analysis |
| T5 | A4 | SHA-256 cache and request log in Firestore |
| T6a | A5 | Incremental Firestore to BigQuery pipeline with Cloud Scheduler |
| T6b | A5 | Reporting page and manual pipeline trigger |
| T7 | A6 | Image cleanup policy, final tidy, destroy and re-apply test |
| Refinement | A1, A2, A3 | Sentence splitter generalised and validated against NLTK punkt; only the selected analyses are computed; comparison table on the results page |
| Evidence | A7 | Usage scripts behind the cost discussion; saved Terraform plans ignored |

## Cost evidence (A7)

The cost discussion uses Cloud Monitoring data, which is kept after `terraform destroy`:

```bash
bash scripts/fetch_usage.sh          # hourly metrics since 30 Nov 2026 into usage/ (git-ignored)
python scripts/summarise_usage.py    # daily requests and billable seconds per service, Firestore and Storage totals
```

`scripts/bq_bytes_billed.sql` lists BigQuery bytes billed per day and caller; run it in the BigQuery console.

## Author

Prakadeesh, MSc Data Science, University of Surrey.

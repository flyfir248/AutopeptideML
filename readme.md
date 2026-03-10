# AutoPeptideML – Quick Start

## Files
| File | Purpose |
|------|---------|
| `apml_cli.py` | Terminal CLI wrapper |
| `Dockerfile`  | Production Docker image |
| `docker-compose.yml` | Convenience compose setup |

---

## 1 · Running locally (no Docker)

```bash
# Install
pip install autopeptideml rdkit mapchiral smilesPE

# Make the CLI executable
chmod +x apml_cli.py

# Interactive wizard
python apml_cli.py build

# Build from an existing config (non-interactive)
python apml_cli.py build --config my_config.yml --outdir results/

# Predict
python apml_cli.py predict results/ peptides.csv --feature-field sequence --output preds.csv

# Validate a config
python apml_cli.py validate my_config.yml

# Check installed packages
python apml_cli.py info
```

---

## 2 · Docker

### Build the image
```bash
docker build -t autopeptideml:latest .
```

### Interactive wizard (mounts your local data/ and output/)
```bash
docker run -it --rm \
  -v $(pwd)/data:/workspace/data \
  -v $(pwd)/output:/workspace/output \
  autopeptideml:latest build
```

### Non-interactive build from config
```bash
docker run -it --rm \
  -v $(pwd)/data:/workspace/data \
  -v $(pwd)/output:/workspace/output \
  -v $(pwd)/my_config.yml:/workspace/my_config.yml \
  autopeptideml:latest build \
    --config /workspace/my_config.yml \
    --outdir /workspace/output
```

### Predict
```bash
docker run --rm \
  -v $(pwd)/output:/workspace/output \
  -v $(pwd)/peptides.csv:/workspace/peptides.csv \
  autopeptideml:latest predict \
    /workspace/output \
    /workspace/peptides.csv \
    --feature-field sequence \
    --output /workspace/output/predictions.csv
```

### Environment info inside container
```bash
docker run --rm autopeptideml:latest info
```

---

## 3 · Docker Compose

```bash
# Build and run wizard
docker compose run --rm apml build

# Predict
docker compose run --rm apml predict /workspace/output /workspace/data/peptides.csv
```

---

## Config file reference (YAML)

```yaml
outputdir: output/my_experiment

pipeline:
  data_path: data/my_peptides.csv
  label_field: label         # column with 0/1 or float labels
  feature_field: sequence    # column with AA sequences / SMILES
  task: classification       # or regression
  seq_type: sequences        # or macromolecules

representation:
  reps:
    - esm2                   # language model embedding
    - ecfp                   # molecular fingerprint (needs rdkit)

train:
  models: [rf, svm, lr, xgb]
  task: classification

databases:
  negative_sampling: false   # set true to auto-sample negatives

test:
  method: mmseqs2            # sequence-similarity-based split
  threshold: 0.3             # max allowed similarity between train/test
```
#!/usr/bin/env python3
"""
AutoPeptideML CLI Wrapper
A terminal-friendly interface for building and using peptide ML models.
"""

import argparse
import sys
import os
import json
import yaml
import textwrap
from pathlib import Path


# ─────────────────────────────────────────────
# ANSI colour helpers
# ─────────────────────────────────────────────
BOLD   = "\033[1m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
CYAN   = "\033[96m"
RESET  = "\033[0m"

def banner():
    print(f"""
{CYAN}{BOLD}
 █████╗ ██╗   ██╗████████╗ ██████╗ ██████╗ ███████╗██████╗ ████████╗██╗██████╗ ███████╗███╗   ███╗██╗
██╔══██╗██║   ██║╚══██╔══╝██╔═══██╗██╔══██╗██╔════╝██╔══██╗╚══██╔══╝██║██╔══██╗██╔════╝████╗ ████║██║
███████║██║   ██║   ██║   ██║   ██║██████╔╝█████╗  ██████╔╝   ██║   ██║██║  ██║█████╗  ██╔████╔██║██║
██╔══██║██║   ██║   ██║   ██║   ██║██╔═══╝ ██╔══╝  ██╔═══╝    ██║   ██║██║  ██║██╔══╝  ██║╚██╔╝██║██║
██║  ██║╚██████╔╝   ██║   ╚██████╔╝██║     ███████╗██║        ██║   ██║██████╔╝███████╗██║ ╚═╝ ██║███████╗
╚═╝  ╚═╝ ╚═════╝    ╚═╝    ╚═════╝ ╚═╝     ╚══════╝╚═╝        ╚═╝   ╚═╝╚═════╝ ╚══════╝╚═╝     ╚═╝╚══════╝
{RESET}{YELLOW}  Trustworthy · Interpretable · Reproducible · State-of-the-art{RESET}
""")

def info(msg):  print(f"{GREEN}[INFO]{RESET}  {msg}")
def warn(msg):  print(f"{YELLOW}[WARN]{RESET}  {msg}")
def error(msg): print(f"{RED}[ERROR]{RESET} {msg}"); sys.exit(1)
def step(msg):  print(f"\n{CYAN}{BOLD}──── {msg} ────{RESET}")


# ─────────────────────────────────────────────
# Dependency check
# ─────────────────────────────────────────────
def check_deps():
    missing = []
    for pkg in ["autopeptideml", "pandas", "numpy", "yaml"]:
        try:
            __import__(pkg if pkg != "yaml" else "yaml")
        except ImportError:
            missing.append(pkg)
    if missing:
        error(f"Missing packages: {', '.join(missing)}\n"
              f"  Run: pip install autopeptideml")


# ─────────────────────────────────────────────
# Sub-commands
# ─────────────────────────────────────────────

def cmd_build(args):
    """Interactive model building."""
    check_deps()
    step("Build Model")

    if args.config:
        # Non-interactive: use provided config
        if not Path(args.config).exists():
            error(f"Config file not found: {args.config}")
        info(f"Loading config from {args.config}")
        with open(args.config) as f:
            config = yaml.safe_load(f)
        config.setdefault("outputdir", args.outdir or "apml_output")
    else:
        # Interactive wizard
        config = interactive_wizard(args.outdir)

    outdir = config["outputdir"]
    Path(outdir).mkdir(parents=True, exist_ok=True)
    config_path = Path(outdir) / "setup-config.yml"
    with open(config_path, "w") as f:
        yaml.dump(config, f, default_flow_style=False)
    info(f"Config saved → {config_path}")

    # Import and run AutoPeptideML
    try:
        from autopeptideml import AutoPeptideML
    except ImportError:
        error("autopeptideml is not installed. Run: pip install autopeptideml")

    step("Initialising AutoPeptideML")
    apml = AutoPeptideML(config)

    step("Building Pipeline")
    apml.get_pipeline()

    step("Loading Database")
    apml.get_database()

    step("Computing Representations")
    apml.get_reps()

    step("Partitioning Dataset")
    apml.get_test()

    step("Preparing Trainer")
    apml.get_train()

    step("Running Hyperparameter Optimisation")
    models = apml.run_hpo()

    step("Evaluating Models")
    results = apml.run_evaluation(models)
    print(results.to_string())

    step("Saving Experiment")
    apml.save_experiment(
        model_backend=args.backend,
        save_reps=args.save_reps,
        save_test=True,
        save_all_models=True,
    )
    apml.save_database()

    info(f"Done! Results saved to: {outdir}")


def interactive_wizard(outdir_arg):
    """Walk the user through building a config interactively."""
    print(f"\n{BOLD}Welcome to the AutoPeptideML interactive setup wizard.{RESET}")
    print("Press Enter to accept defaults shown in [brackets].\n")

    def ask(prompt, default=None, choices=None):
        suffix = f" [{default}]" if default else ""
        if choices:
            suffix += f" ({'/'.join(choices)})"
        while True:
            val = input(f"  {prompt}{suffix}: ").strip()
            if not val and default is not None:
                return default
            if choices and val not in choices:
                print(f"    Please choose one of: {', '.join(choices)}")
                continue
            if val:
                return val

    outdir   = ask("Output directory", outdir_arg or "apml_output")
    task     = ask("Modelling task", "classification", ["classification", "regression"])
    seq_type = ask("Peptide definition", "sequences", ["sequences", "macromolecules"])
    data_path = ask("Path to dataset (CSV/TSV/FASTA)", "data.csv")
    label_col = ask("Label column name", "label")
    seq_col   = ask("Sequence / SMILES column name", "sequence")

    print(f"\n  Available models: knn, adaboost, rf, svm, lr, mlp, xgb")
    models_str = ask("Models to consider (comma-separated)", "rf,svm,lr")
    models = [m.strip() for m in models_str.split(",")]

    print(f"\n  Representations: esm2, prot_t5, one-hot, ecfp, fcfp, mapc, pepfunn")
    rep_str = ask("Representations (comma-separated)", "esm2")
    reps = [r.strip() for r in rep_str.split(",")]

    neg_sampling = ask("Auto-sample negatives?", "no", ["yes", "no"]) == "yes"

    config = {
        "outputdir": outdir,
        "pipeline": {
            "data_path": data_path,
            "label_field": label_col,
            "feature_field": seq_col,
            "task": task,
            "seq_type": seq_type,
        },
        "representation": {"reps": reps},
        "train": {"models": models, "task": task},
        "databases": {"negative_sampling": neg_sampling},
        "test": {"method": "mmseqs2", "threshold": 0.3},
    }
    return config


def cmd_predict(args):
    """Run predictions with a saved model."""
    check_deps()
    step("Predict")

    if not Path(args.model_dir).exists():
        error(f"Model directory not found: {args.model_dir}")
    if not Path(args.features).exists():
        error(f"Features file not found: {args.features}")

    try:
        import pandas as pd
        from autopeptideml import AutoPeptideML
    except ImportError:
        error("autopeptideml is not installed.")

    # Load a minimal config pointing at the saved experiment
    config_path = Path(args.model_dir) / "setup-config.yml"
    if not config_path.exists():
        error(f"No setup-config.yml found in {args.model_dir}")
    with open(config_path) as f:
        config = yaml.safe_load(f)

    apml = AutoPeptideML(config)
    df = pd.read_csv(args.features)

    info(f"Loaded {len(df)} rows from {args.features}")
    info(f"Running predictions (backend={args.backend}) …")

    preds = apml.predict(
        df=df,
        feature_field=args.feature_field,
        experiment_dir=args.model_dir,
        backend=args.backend,
    )

    df["score"] = preds
    out = args.output or "predictions.csv"
    df.to_csv(out, index=False)
    info(f"Predictions saved → {out}")
    print(df[["score"]].describe().to_string())


def cmd_info(args):
    """Print system / package information."""
    step("Environment Info")
    import platform
    print(f"  Python     : {platform.python_version()}")
    print(f"  Platform   : {platform.system()} {platform.release()}")

    pkgs = ["autopeptideml", "pandas", "numpy", "sklearn",
            "torch", "transformers", "rdkit", "onnx"]
    for pkg in pkgs:
        try:
            mod = __import__(pkg)
            ver = getattr(mod, "__version__", "installed")
            print(f"  {pkg:<20}: {GREEN}{ver}{RESET}")
        except ImportError:
            print(f"  {pkg:<20}: {YELLOW}not installed{RESET}")


def cmd_validate_config(args):
    """Validate a YAML config file."""
    step("Validate Config")
    if not Path(args.config).exists():
        error(f"File not found: {args.config}")
    with open(args.config) as f:
        config = yaml.safe_load(f)
    required = ["outputdir", "pipeline", "representation", "train", "databases", "test"]
    missing = [k for k in required if k not in config]
    if missing:
        warn(f"Missing keys: {', '.join(missing)}")
    else:
        info("Config is valid ✓")
    print(yaml.dump(config, default_flow_style=False))


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def build_parser():
    parser = argparse.ArgumentParser(
        prog="apml",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(f"""\
            {BOLD}AutoPeptideML CLI{RESET}
            Build trustworthy peptide bioactivity ML models.

            Commands:
              build     Interactive model building wizard
              predict   Run predictions with a saved model
              info      Show environment & package versions
              validate  Validate a YAML config file
        """),
    )
    sub = parser.add_subparsers(dest="command")

    # ── build ──
    p_build = sub.add_parser("build", help="Build a new peptide ML model")
    p_build.add_argument("--outdir",    "-o", default=None,    help="Output directory")
    p_build.add_argument("--config",    "-c", default=None,    help="Path to YAML config (skips wizard)")
    p_build.add_argument("--backend",   "-b", default="onnx",  choices=["onnx", "joblib"], help="Model save backend")
    p_build.add_argument("--save-reps", action="store_true",   help="Also save precomputed representations")

    # ── predict ──
    p_pred = sub.add_parser("predict", help="Predict with a saved model")
    p_pred.add_argument("model_dir",                           help="Directory of saved experiment")
    p_pred.add_argument("features",                            help="CSV with peptide sequences")
    p_pred.add_argument("--feature-field", "-f", default="sequence", help="Column with sequences")
    p_pred.add_argument("--output",        "-o", default=None,       help="Output CSV path")
    p_pred.add_argument("--backend",       "-b", default="onnx",     choices=["onnx", "joblib"])

    # ── info ──
    sub.add_parser("info", help="Show installed package versions")

    # ── validate ──
    p_val = sub.add_parser("validate", help="Validate a YAML config file")
    p_val.add_argument("config", help="Path to YAML config")

    return parser


def main():
    banner()
    parser = build_parser()
    args = parser.parse_args()

    dispatch = {
        "build":    cmd_build,
        "predict":  cmd_predict,
        "info":     cmd_info,
        "validate": cmd_validate_config,
    }

    if args.command not in dispatch:
        parser.print_help()
        sys.exit(0)

    dispatch[args.command](args)


if __name__ == "__main__":
    main()
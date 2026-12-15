"""Run configurations of the EricaNext chain (config/stage1/*.json, config/stage2/*.json).

    import ericanext_config as ec
    cfg = ec.load("smile3_tpc_only")
    cfg["chain"]                     # module order
    cfg["parameters"]["TPC_CalcFADC"]    # {"base_window": 30.0, "threshold": 20.0, ...}

Keys starting with "_" are comments and are dropped by load(); in strings
"{data_root}" is replaced by data_root() and "{repo}" by the top of this repository.
SMILE-2+ configurations (config/smile2p/, modules *_2p):
"{data_top}" is replaced by data_top_2p(), "{tpc_caldata}" by tpc_caldata_2p() and "{sim_data}" by sim_data_2p().
"""
import json
import os
import sys
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent
REPO_DIR = CONFIG_DIR.parent

# The SMILE-3 DAQ data. Layout:
#   <data_root>/storage_g<n>/run_<YYYYMMDD>T<hhmmss>Z/   one run: tpc_enc_a<board>_<file>.raw, tpc_enc_c<board>_<file>.raw
# To use another directory, keep the same layout and set $SMILE3_DATA to the directory that holds storage_g0/ etc.
DATA_DIR = REPO_DIR / "mount_data"


def data_root():
    """{data_root}: directory that holds storage_g<n>/. $SMILE3_DATA, else DATA_DIR (mount_data/ in this repository).
    No other directory is searched: when no storage_g*/ is found there, a warning tells which directory was used."""
    root = Path(os.environ.get("SMILE3_DATA", DATA_DIR)).expanduser()
    if not any(root.glob("storage_g*")):
        src = "$SMILE3_DATA" if "SMILE3_DATA" in os.environ else "DATA_DIR (mount_data/)"
        print(f"ericanext_config: WARNING: no storage_g*/ in {root} (from {src}). "
              "SMILE3_DATA must be the directory that holds storage_g0/ etc.", file=sys.stderr)
    return root


# The SMILE-2+ data of EricaNext_try (on the lab NAS). Layout:
#   calibration_data/sm2+_cal_rawdata/<date>_<Period>/   raw data (uTPC_*.raw, HA*.raw) and drift_velocity.dat
#   calibration_data/param/<date>/                        calibration files (Calibration*.dat, MDF, Cal_HA, HAs.pos, ...)
#   TPC_caldata/<date>/<Period>_TPC/                      TPC-only calibration runs (Ba-133, 2017-12-19/20)
#   simulation_data/parameters/smile2p_sim_data/          simulation data
# To use a copy elsewhere, keep the same layout and set $SMILE2P_DATA to the directory that holds calibration_data/ etc.
DATA_DIR_2P = "/mnt/nas_eureka/onoda/EricaNext_try_data/SMILE2+"


def data_root_2p():
    """Top of the SMILE-2+ data: the directory with calibration_data/, TPC_caldata/ and simulation_data/ inside.
    $SMILE2P_DATA, else DATA_DIR_2P (the NAS). No other directory is searched."""
    root = Path(os.environ.get("SMILE2P_DATA", DATA_DIR_2P)).expanduser()
    if not any((root / d).is_dir() for d in ("calibration_data", "TPC_caldata", "simulation_data")):
        src = "$SMILE2P_DATA" if "SMILE2P_DATA" in os.environ else "DATA_DIR_2P (the NAS)"
        print(f"ericanext_config: WARNING: no calibration_data/, TPC_caldata/ or simulation_data/ in {root} (from {src}). "
              "SMILE2P_DATA must be the directory that holds them (= SMILE2+ on the NAS).", file=sys.stderr)
    return root


def data_top_2p():
    """{data_top}: directory that holds sm2+_cal_rawdata/ and param/."""
    return data_root_2p() / "calibration_data"


def tpc_caldata_2p():
    """{tpc_caldata}: directory of the SMILE-2+ TPC-only calibration runs (<date>/<Period>_TPC/)."""
    return data_root_2p() / "TPC_caldata"


def sim_data_2p():
    """{sim_data}: directory of the SMILE-2+ simulation data."""
    return data_root_2p() / "simulation_data" / "parameters" / "smile2p_sim_data"


def available():
    return sorted(p.stem for p in CONFIG_DIR.rglob("*.json"))


def _resolve(obj, subs):
    if isinstance(obj, dict):
        return {k: _resolve(v, subs) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, list):
        return [_resolve(v, subs) for v in obj]
    if isinstance(obj, str):
        for key, value in subs.items():
            if key in obj:
                obj = obj.replace(key, str(value()))
        return obj
    return obj


def config_path(name):
    """Resolve a short unique name, a stage-relative name, or an explicit JSON path."""
    path = Path(name).expanduser()
    if path.suffix == ".json" and path.is_file():
        return path
    candidate = CONFIG_DIR / (str(path) if path.suffix == ".json" else str(path) + ".json")
    if candidate.is_file():
        return candidate
    matches = list(CONFIG_DIR.rglob(path.stem + ".json")) if path.parent == Path(".") else []
    if len(matches) != 1:
        raise ValueError(f"設定ファイルを一意に選べません: {name} (候補: {matches})")
    return matches[0]


# SMILE-3 TPC modules renamed on 2026-12-15 (TPC_ prefix). Old names in config files and --set are read as the new ones.
MODULE_RENAMES = {
    "ReadData": "TPC_ReadData",
    "CalcFADC": "TPC_CalcFADC",
    "TOT_Skewness": "TPC_TOT_Skewness",
    "ElectronDirectionPCA": "TPC_ElectronDirectionPCA",
}


_WARNED = set()


def new_module_name(name, where=""):
    """The current name of a module; warns once per old name and place"""
    if name in MODULE_RENAMES:
        new = MODULE_RENAMES[name]
        if (name, where) not in _WARNED:
            _WARNED.add((name, where))
            print(f"ericanext_config: WARNING: module {name} was renamed to {new}{where}; read as {new}", file=sys.stderr)
        return new
    return name


def rename_modules(cfg, where=""):
    """Replace old module names in chain, parameters and Reconstruct.electron_direction"""
    if "chain" in cfg:
        cfg["chain"] = [new_module_name(m, where) for m in cfg["chain"]]
    params = cfg.get("parameters", {})
    for old in [m for m in params if m in MODULE_RENAMES]:
        new = new_module_name(old, where)
        if new in params:
            raise ValueError(f"both {old} and {new} are in the parameters{where}")
        params[new] = params.pop(old)
    rec = params.get("Reconstruct", {})
    if rec.get("electron_direction") in MODULE_RENAMES:
        rec["electron_direction"] = MODULE_RENAMES[rec["electron_direction"]]
    return cfg


def write_config(name, changes, path):
    """Copy the configuration `name` with some parameters changed, write it to `path` (JSON) and return the path.

    changes: {module: {parameter: value}}, the same nesting as "parameters" of the config file, e.g.
        {"TPC_Calibration": {"Image_XY_TH": True}, "Reconstruct": {"source_position": [0.0, 0.0, -152.0]}}
    Floats must be written as floats (30.0, not 30). The copy keeps _doc / _units and the placeholders ({repo} ...),
    and lists the changes in "_comment", so the written file records the values used for a run.
    """
    src = config_path(name)
    with open(src) as fp:
        raw = json.load(fp)
    rename_modules(raw, f" ({os.path.basename(src)})")
    params = raw.setdefault("parameters", {})
    notes = [f"copied from {src} by ericanext_config.write_config, with these changes:"]
    for module, values in changes.items():
        module = new_module_name(module, " (write_config)")
        if module not in raw.get("chain", []):
            raise ValueError(f"write_config: {module} is not in the chain of {name}")
        for key, value in values.items():
            params.setdefault(module, {})[key] = value
            notes.append(f"{module}.{key} = {json.dumps(value, ensure_ascii=False)}")
    comment = raw.get("_comment", [])
    raw["_comment"] = notes + (comment if isinstance(comment, list) else [comment])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
    return path


def load(name):
    """Load a configuration from stage1/, stage2/, or an explicit JSON path."""
    path = config_path(name)
    with open(path) as fp:
        raw = json.load(fp)
    rename_modules(raw, f" ({os.path.basename(path)})")
    return _resolve(raw, {"{data_root}": data_root, "{repo}": lambda: REPO_DIR,
                          "{data_top}": data_top_2p, "{tpc_caldata}": tpc_caldata_2p, "{sim_data}": sim_data_2p})

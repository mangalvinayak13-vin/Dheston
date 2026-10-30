#!/usr/bin/env bash
# Heavy runs of the quality-first upgrade of the PINN-integrated calibration (plan: wide-box surrogate, jump mixing, v3 calibration study).
# Protocols, written before any of these runs: results/pinn_wide/PROTOCOL.md, results/pinn_calib_v3/PROTOCOL.md.
#
# Run from the repository root on the machine that has the NSE data cache (data/nse_index or data/cache, data/results/walk_dh_main.pkl) and the MPS GPU.
# One stage at a time; every stage is resumable (it skips what is cached).  Approximate costs are from results/pinn2's timings on the same Mac.
#
#   bash run_v3.sh check          # fast tests of the new code (about 5 minutes)
#   bash run_v3.sh wide-labels    # wide-box domain and label sets with exact derivatives (minutes, 8 processes)
#   bash run_v3.sh wide-probe     # the pre-registered ablation, 2 x 30k steps (about 1 hour); then write results/pinn_wide/tables/probe_choice.json by the protocol's rule
#   bash run_v3.sh wide-train     # 3 seeds x 400k steps, EMA (about 7-9 hours per seed)
#   bash run_v3.sh wide-eval      # acceptance of the wide ensemble: real held-out chains, validity sets, jump mixing on every development day
#   bash run_v3.sh calib dh       # v3 calibration study of the diffusion model: reference, design, test, report
#                                 #   PINNCAL3_WORKERS=6 bash run_v3.sh calib dh  runs 6 days at a time, one per core (same results)
#   bash run_v3.sh calib dhj      # the same for the jump model (headline model)
#   bash run_v3.sh multistart dh  # study 2 (results/pinn_calib_v3/PROTOCOL_MULTISTART.md): plain exact multi-start; needs 'calib dh' done first. PINNCAL3_WORKERS=6 works here too
#   bash run_v3.sh forecast dhj   # end-to-end: next-day forecasts from independent daily fits by each method (118 days; add 'all' for every day)
#   bash run_v3.sh synthetic      # the container version of the study on synthetic surfaces (no NSE data needed)
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-python3}
export DH_DEVICE=${DH_DEVICE:-mps}
export DH_DATA_CPU=${DH_DATA_CPU:-1}          # results/pinn2: keeps label tables in CPU memory (macOS MPS regression workaround)

case "${1:-}" in
  check)
    $PY -m pytest -q tests/test_pricegrad.py tests/test_jumpmix.py tests/test_calib_pinn.py tests/test_pinn2.py ;;
  wide-labels)
    $PY dh2/pinn2/final_wide.py domain
    $PY dh2/pinn2/final_wide.py labels 8 ;;
  wide-probe)
    $PY dh2/pinn2/final_wide.py probe
    echo "Now write results/pinn_wide/tables/probe_choice.json, e.g. {\"lam_sens\": 0.0, \"rule\": \"results/pinn_wide/PROTOCOL.md\"}, from tables/probe_sens.csv." ;;
  wide-train)
    test -f results/pinn_wide/tables/probe_choice.json || { echo "probe_choice.json missing: run wide-probe and record the choice first"; exit 1; }
    $PY dh2/pinn2/final_wide.py train 0 1 2 ;;
  wide-eval)
    $PY dh2/pinn2/final_wide.py eval
    $PY exp_jumpmix_check.py --workers 8 --ckpts 'results/pinn_wide/checkpoints/wide_*_s*.pt' --tag wide ;;
  calib)
    m=${2:?model: dh or dhj}
    for st in reference design test report; do
      $PY exp_pinn_calib_v3.py "$st" --model "$m"
    done ;;
  multistart)
    m=${2:?model: dh or dhj}
    for st in design test report; do
      $PY exp_multistart_v3.py "$st" --model "$m"
    done ;;
  forecast)
    m=${2:-dhj}; days=${3:-sample}               # 'sample' = the 118 paired test days; 'all' = every consecutive test pair (about a day of compute per method)
    for meth in accel exact4_conv exact4_fd; do
      $PY exp_forecast_v3.py run --model "$m" --method "$meth" --days "$days"
    done
    $PY exp_forecast_v3.py report --model "$m" ;;
  synthetic)
    for m in dh dhj; do
      for st in reference design test report; do
        $PY exp_pinn_calib_v3.py "$st" --model "$m" --synthetic
      done
    done ;;
  *)
    sed -n '2,18p' "$0"; exit 1 ;;
esac

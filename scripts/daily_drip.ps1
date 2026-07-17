<#
    daily_drip.ps1 — one unattended daily cycle of the mid-stress data drip.

    Steps, in order:
      1. Skip if the mid cells are already complete (DRIP_COMPLETE marker).
      2. Run the mid-stress eval until Groq's daily TPD cap stops it.
      3. Canonicalize the append-only records log (dedup, one row per cell).
      4. Refresh the inference / robustness / mixed-effects snapshots.
      5. Regenerate the rerun-progress figure.
      6. If both mid intervention cells have reached the target n, write the
         DRIP_COMPLETE marker so subsequent runs no-op.

    Everything is appended to results/runs/headline/daily_drip.log with
    timestamps. Designed to be launched by Windows Task Scheduler; it is
    self-terminating once the data goal is met.

    Manual run:  powershell -ExecutionPolicy Bypass -File scripts\daily_drip.ps1
#>

$ErrorActionPreference = 'Stop'

# Repo root = parent of the scripts/ dir this file lives in.
$Repo   = Split-Path -Parent $PSScriptRoot
$Py     = Join-Path $Repo '.venv\Scripts\python.exe'
$RunDir = Join-Path $Repo 'results\runs\headline'
$Records = Join-Path $RunDir 'records.jsonl'
$Marker = Join-Path $RunDir 'DRIP_COMPLETE'
$Log    = Join-Path $RunDir 'daily_drip.log'
$TargetN = 380          # accept 380/400; the shortfall is dropped 429s
Set-Location $Repo

function Write-Log($msg) {
    $ts = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    "$ts  $msg" | Tee-Object -FilePath $Log -Append | Out-Null
}

Write-Log '=== daily_drip start ==='

if (Test-Path $Marker) {
    Write-Log 'DRIP_COMPLETE marker present — mid cells already full, nothing to do. Exiting.'
    Write-Log '=== daily_drip end (noop) ==='
    exit 0
}
if (-not (Test-Path $Py)) {
    Write-Log "ERROR: venv python not found at $Py — aborting."
    exit 1
}

# 1. Run the mid-stress drip until the daily TPD cap halts it. The runner is
#    append-only/resumable and the token-aware pacer keeps it under TPM, so a
#    non-zero exit here (quota reached) is expected, not a failure.
Write-Log 'Running mid-stress eval (eval-pilot -s mid)...'
& $Py -m schemastress eval-pilot -o results/runs/headline --limit -1 -s mid --max-retries 2 *>> $Log
Write-Log "eval-pilot exited (code $LASTEXITCODE — non-zero at TPD cap is expected)."

# 2. Canonicalize the append-only log before any analysis.
Write-Log 'Deduping records...'
& $Py scripts/dedup_records.py $Records --write *>> $Log

# 3. Refresh snapshots (best-effort — one failing analysis must not abort the rest).
foreach ($script in 'run_inference.py', 'run_robustness.py', 'run_mixed_effects.py') {
    Write-Log "Refreshing snapshot: $script"
    try   { & $Py "scripts/$script" *>> $Log }
    catch { Write-Log "WARN: $script failed: $_" }
}

# 4. Regenerate the progress figure (best-effort).
try   { & $Py scripts/plot_rerun_progress.py *>> $Log }
catch { Write-Log "WARN: plot_rerun_progress failed: $_" }

# 5. Completion check: count usable (non-error) records in the two mid
#    intervention cells; write the marker once both reach target.
$check = @"
import json
from collections import Counter
c = Counter()
for line in open(r'$Records', encoding='utf-8'):
    line = line.strip()
    if not line:
        continue
    r = json.loads(line)
    if r.get('error') or r.get('stress_level') != 'mid':
        continue
    if r.get('model_id') not in ('llama-3.1-8b', 'llama-3.1-8b-instant'):
        continue
    c[r['decoding_method']] += 1
cj = c.get('constrained_json_schema', 0)
cv = c.get('constrained_plus_verifier', 0)
print(f'MIDCOUNT constrained={cj} verifier={cv}')
print('COMPLETE' if (cj >= $TargetN and cv >= $TargetN) else 'INCOMPLETE')
"@
$out = & $Py -c $check
$out | ForEach-Object { Write-Log $_ }

if ($out -match 'COMPLETE') {
    "mid cells reached target n=$TargetN on $((Get-Date).ToString('yyyy-MM-dd'))" |
        Out-File -FilePath $Marker -Encoding utf8
    Write-Log 'Both mid cells complete — wrote DRIP_COMPLETE marker. Future runs will no-op.'
    Write-Log 'You can now delete the scheduled task: schtasks /Delete /TN SchemaStressDailyDrip /F'
}

Write-Log '=== daily_drip end ==='

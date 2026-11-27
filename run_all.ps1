<#
    Read-only verification is the default. RebuildDerived and Training write files.

    Usage:
        .\run_all.ps1
        .\run_all.ps1 -RebuildDerived
        $env:E2_DATA = "D:\private-pv-data"
        .\run_all.ps1 -Training -Device cuda
#>
param(
    [switch]$RebuildDerived,
    [switch]$Training,
    [string]$Python = "python",
    [string]$Device = "cuda"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if (-not $RebuildDerived -and -not $Training) {
    & $Python "04_code\05_statistics\verify_package.py"
    if ($LASTEXITCODE -ne 0) { throw "package verification failed" }
    return
}

function Step($label, $script, $extra) {
    Write-Host ""
    Write-Host "== $label" -ForegroundColor Cyan
    $args = @($script)
    if ($extra) { $args += $extra }
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "step failed: $script" }
}

if ($Training) {
    if (-not $env:E2_DATA -or -not (Test-Path -LiteralPath $env:E2_DATA)) {
        throw "Training requires E2_DATA to point to the prepared source-data directory. No training was started."
    }
    Write-Host "TRAINING MODE: this takes several hours on a single GPU." -ForegroundColor Yellow
    Step "main matrix 7/14/30/90 d"  "04_code\02_main_matrix\e2_expand_val_nrmse.py" @("--device", $Device)
    Step "main matrix 120/180 d"     "04_code\02_main_matrix\e2_expand_long.py"     @("--device", $Device)
    Step "main matrix 60/150 d"      "04_code\02_main_matrix\e2_expand_mid.py"      @("--device", $Device)
    Step "shifted folds 120/180 d"   "04_code\02_main_matrix\e2_expand_s2.py"       @("--device", $Device)
    Step "autumn fold"               "04_code\02_main_matrix\e2_expand_f4.py"       @("--device", $Device)
    Step "PatchTST backbone"         "04_code\03_backbone_and_external\e2_patchtst_seedfix.py" @("--device", $Device, "--seeds", "3")
    Step "external benchmark"        "04_code\03_backbone_and_external\e2c_external.py"        @("--device", $Device, "--seeds", "2")
    Step "scratch epoch curves"      "04_code\04_decision_rule\e2_scratch_curve_final.py"      @("--device", $Device, "--seeds", "3")
    Step "DM tests"                  "04_code\05_statistics\dm_all_gpu.py"          @("--device", $Device, "--seeds", "3")
}

Step "DM combination (Holm)"          "04_code\05_statistics\dm_brown.py"
Step "DM fold-correlation sensitivity" "04_code\05_statistics\dm_sensitivity.py"
Step "decision rule table"            "04_code\04_decision_rule\decision_rule_final.py"
Step "long-budget 5/6-site summary"   "04_code\05_statistics\long5_stats.py"
Step "TOST equivalence tests"         "04_code\05_statistics\analyze_tost.py"
Step "paper tables"                   "04_code\05_statistics\build_paper_tables.py"

Step "figures 3-6"                    "04_code\06_figures\gen_exp_figs_v2.py"
Step "figure 7"                       "04_code\06_figures\fig_decision_rule_final.py"
Step "figure 8"                       "04_code\06_figures\fig_external_vs_main_final.py"
Step "manuscript tables and embedded figures" "04_code\05_statistics\sync_manuscript_artifacts.py"
Step "file manifest"                   "04_code\05_statistics\build_manifest.py"

Write-Host ""
Write-Host "done." -ForegroundColor Green
Write-Host "results -> $root\03_results\raw"
Write-Host "figures -> $root\02_figures"

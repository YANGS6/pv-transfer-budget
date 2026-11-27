<#
    One-click reproduction of the archived results.

    Usage (from the clean-result folder):
        .\run_all.ps1                 # statistics + figures only  (~2 min, CPU)
        .\run_all.ps1 -Training       # also rerun the training matrices  (hours, GPU)
        .\run_all.ps1 -Python "D:\python64\python.exe"

    Everything writes back into 03_results\raw and 02_figures by default,
    overwriting them with identical content (the runs are deterministic).
    Set $env:E2_OUT / $env:E2_FIG first if you want an isolated run.
#>
param(
    [switch]$Training,
    [string]$Python = "python",
    [string]$Device = "cuda"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Step($label, $script, $extra) {
    Write-Host ""
    Write-Host "== $label" -ForegroundColor Cyan
    $args = @($script)
    if ($extra) { $args += $extra }
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "step failed: $script" }
}

if ($Training) {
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

Step "figures 3-6"                    "04_code\06_figures\gen_exp_figs_v2.py"
Step "figure 7"                       "04_code\06_figures\fig_decision_rule_final.py"
Step "figure 8"                       "04_code\06_figures\fig_external_vs_main_final.py"

Write-Host ""
Write-Host "done." -ForegroundColor Green
Write-Host "results -> $root\03_results\raw"
Write-Host "figures -> $root\02_figures"
$ErrorActionPreference = 'Continue'
$env:PYTHONIOENCODING = 'utf-8'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
Write-Output ("campaign start " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
python -u -X utf8 scripts\slowcool_driver.py --secs 1800 --seeds 1 --ids work\ids_sc_starts30.txt --start starts --threads 18 --cfg anneal.cfg --out work\best_slowcool.csv --seed-base 2000 *>> work\slowcool_campaign.log
python -u -X utf8 scripts\slowcool_driver.py --secs 1800 --seeds 1 --ids work\ids_sc_frontier30.txt --start frontier --threads 18 --cfg anneal.cfg --out work\best_slowcool.csv --seed-base 3000 *>> work\slowcool_campaign.log
Write-Output ("campaign done " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))

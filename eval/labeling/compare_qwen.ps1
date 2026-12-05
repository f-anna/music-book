<#
Qwen3-4B ratings vs. the encoder scores on the gold segments (RESULTS-QWEN.md).

Plausibility checks without hand labels: scale use, dimension correlations, per-book profiles,
tension through the book, tags, rationale length, failures; then Spearman agreement with the
encoders (per segment aggregated like ../common/aggregate.py: word-weighted mean, p10, p90,
-low, high; quartile cuts pooled over all scored sentences).

Written in PowerShell (5.1, no modules) because the laptop it was first run on had no Python.
Inputs (data/, gitignored): scores/qwen3-4b.csv from the Kaggle run (labeling.ipynb, section 3),
scores/<encoder>.csv, books.json, segments.jsonl.

Usage, from this folder:  powershell -File compare_qwen.ps1 > data\scores\compare_qwen.txt
#>
param(
  [string]$Data = (Join-Path $PSScriptRoot "data"),
  [string]$Qwen = (Join-Path $PSScriptRoot "data\scores\qwen3-4b.csv"),
  [string]$EncDir = (Join-Path $PSScriptRoot "data\scores")
)
$BooksPath = Join-Path $Data "books.json"
$Segs = Join-Path $Data "segments.jsonl"
if (-not (Test-Path (Join-Path $EncDir "pert.csv")) -and (Test-Path (Join-Path $EncDir "data\scores\pert.csv"))) {
  $EncDir = Join-Path $EncDir "data\scores"      # the Kaggle output zip unpacked one level too deep
}
$ErrorActionPreference = "Stop"
$inv = [Globalization.CultureInfo]::InvariantCulture
function F([double]$x, [string]$f = "0.00") { $x.ToString($f, $inv) }
function Num($s) { [double]::Parse($s, $inv) }

function Ranks([double[]]$x) {
  $n = $x.Length; $idx = 0..($n - 1) | Sort-Object { $x[$_] }
  $r = New-Object double[] $n; $i = 0
  while ($i -lt $n) {
    $j = $i; while ($j + 1 -lt $n -and $x[$idx[$j + 1]] -eq $x[$idx[$i]]) { $j++ }
    $avg = ($i + $j) / 2.0 + 1
    for ($k = $i; $k -le $j; $k++) { $r[$idx[$k]] = $avg }
    $i = $j + 1
  }
  , $r
}
function Pearson([double[]]$a, [double[]]$b) {
  $n = $a.Length; $ma = ($a | Measure-Object -Average).Average; $mb = ($b | Measure-Object -Average).Average
  $sab = 0; $saa = 0; $sbb = 0
  for ($i = 0; $i -lt $n; $i++) { $da = $a[$i] - $ma; $db = $b[$i] - $mb; $sab += $da * $db; $saa += $da * $da; $sbb += $db * $db }
  if ($saa -eq 0 -or $sbb -eq 0) { return [double]::NaN }
  $sab / [math]::Sqrt($saa * $sbb)
}
function Spearman([double[]]$a, [double[]]$b) { Pearson (Ranks $a) (Ranks $b) }
function Quantile([double[]]$xs, [double]$q) {
  $s = $xs | Sort-Object; $pos = $q * ($s.Count - 1); $lo = [math]::Floor($pos); $hi = [math]::Min($lo + 1, $s.Count - 1)
  $s[$lo] + ($s[$hi] - $s[$lo]) * ($pos - $lo)
}

# --- Qwen ---
$q = Import-Csv $Qwen -Encoding UTF8
foreach ($r in $q) { $r.valence = [int]$r.valence; $r.arousal = [int]$r.arousal; $r.tension = [int]$r.tension }

$nseg = @{}   # book key -> number of segments (for the position in the book)
$raw = Get-Content -Raw -Encoding UTF8 $BooksPath
foreach ($m in [regex]::Matches($raw, '"key":\s*"([^"]+)"[\s\S]*?"segments":\s*(\d+)')) { $nseg[$m.Groups[1].Value] = [int]$m.Groups[2].Value }
"books with segment counts: $($nseg.Count)"
"## Qwen: $($q.Count) segments"
"### value counts 1..5"
foreach ($d in "valence", "arousal", "tension") {
  "$d : " + ((1..5 | ForEach-Object { $v = $_; @($q | Where-Object { $_.$d -eq $v }).Count }) -join " / ") +
  "   mean " + (F ($q | Measure-Object $d -Average).Average) + " sd " + (F ([math]::Sqrt((($q | ForEach-Object { $_.$d }) | ForEach-Object { $_ * $_ } | Measure-Object -Average).Average - [math]::Pow(($q | Measure-Object $d -Average).Average, 2))))
}
"### dimension correlations (Spearman), all and mean within book"
$pairs = @(("valence", "arousal"), ("valence", "tension"), ("arousal", "tension"))
foreach ($p in $pairs) {
  $all = Spearman ([double[]]($q | ForEach-Object { $_.($p[0]) })) ([double[]]($q | ForEach-Object { $_.($p[1]) }))
  $within = foreach ($g in ($q | Group-Object book)) { Spearman ([double[]]($g.Group | ForEach-Object { $_.($p[0]) })) ([double[]]($g.Group | ForEach-Object { $_.($p[1]) })) }
  $w = $within | Where-Object { -not [double]::IsNaN($_) }
  "$($p[0])-$($p[1]): all $(F $all)  within mean $(F ($w | Measure-Object -Average).Average)  range $(F ($w | Measure-Object -Minimum).Minimum)..$(F ($w | Measure-Object -Maximum).Maximum)"
}
"### per book"
$order = "frankenstein", "silasmarner", "pimpernel", "moby", "baskervilles", "phantom", "threemen", "greengables"
foreach ($bk in $order) {
  $rs = @($q | Where-Object book -eq $bk)
  $tags = @{}; foreach ($r in $rs) { foreach ($t in $r.tags.Split(";")) { $tags[$t] = 1 + [int]$tags[$t] } }
  $top = ($tags.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 4 | ForEach-Object { "$($_.Key) $([math]::Round(100 * $_.Value / $rs.Count))%" }) -join ", "
  "| $bk | $($rs[0].split) | $($rs.Count) | " + (F ($rs | Measure-Object valence -Average).Average) + " | " + (F ($rs | Measure-Object arousal -Average).Average) + " | " + (F ($rs | Measure-Object tension -Average).Average) + " | $top |"
}
"### tension by fifth of the book (seg_index / book segments)"
foreach ($bk in $order) {
  $rs = @($q | Where-Object book -eq $bk)
  $cells = foreach ($k in 0..4) { $g = @($rs | Where-Object { [math]::Min(4, [math]::Floor(5 * [int]$_.seg_index / $nseg[$bk])) -eq $k }); if ($g.Count) { (F ($g | Measure-Object tension -Average).Average) + " ($($g.Count))" } else { "-" } }
  "| $bk | " + ($cells -join " | ") + " |"
}
"### tags overall"
$tags = @{}; foreach ($r in $q) { foreach ($t in $r.tags.Split(";")) { $tags[$t] = 1 + [int]$tags[$t] } }
($tags.GetEnumerator() | Sort-Object Value -Descending | ForEach-Object { "$($_.Key) $($_.Value)" }) -join ", "
"tags per segment: " + (F ($q | ForEach-Object { $_.tags.Split(";").Count } | Measure-Object -Average).Average)
"### rationale words"
$rw = $q | ForEach-Object { $_.rationale.Split(" ", [StringSplitOptions]::RemoveEmptyEntries).Count }
"median " + (Quantile ([double[]]$rw) 0.5) + " max " + ($rw | Measure-Object -Maximum).Maximum + "  >20: " + @($rw | Where-Object { $_ -gt 20 }).Count + "  >25: " + @($rw | Where-Object { $_ -gt 25 }).Count
"### retries / speed"
$q | Where-Object attempts -ne "1" | ForEach-Object { "$($_.segment) attempts $($_.attempts) seed $($_.seed)" }
"seconds: median " + (Quantile ([double[]]($q | ForEach-Object { Num $_.seconds })) 0.5) + " max " + (($q | ForEach-Object { Num $_.seconds }) | Measure-Object -Maximum).Maximum
"### the failed segment"
$failed = Select-String -Path $Segs -Pattern '"id": "moby-0120"' -SimpleMatch | Select-Object -First 1
if ($failed) { $o = $failed.Line | ConvertFrom-Json; "moby-0120 words $($o.words); start: " + (($o.paragraphs -join " ").Substring(0, 200)) }
"### extremes (with rationale)"
foreach ($spec in @(("tension", $true), ("tension", $false), ("valence", $true), ("valence", $false), ("arousal", $true), ("arousal", $false))) {
  $d = $spec[0]; $desc = $spec[1]
  "-- $d $(if ($desc) {'highest'} else {'lowest'})"
  $q | Sort-Object @{Expression = { $_.$d }; Descending = $desc }, segment | Select-Object -First 5 | ForEach-Object { "  $($_.segment) V$($_.valence) A$($_.arousal) T$($_.tension) [$($_.tags)] $($_.rationale)" }
}

# --- encoders, aggregated per segment like eval/common/aggregate.py ---
$ids = @{}; foreach ($r in $q) { $ids[$r.segment] = $true }
function Agg([string]$model, [string]$col) {
  $rows = Import-Csv (Join-Path $EncDir "$model.csv")
  $vals = [double[]]($rows | ForEach-Object { Num $_.$col })
  $q25 = Quantile $vals 0.25; $q75 = Quantile $vals 0.75    # pooled over all scored sentences
  $out = @{}
  foreach ($g in ($rows | Where-Object { $ids.ContainsKey($_.segment) } | Group-Object segment)) {
    $v = [double[]]($g.Group | ForEach-Object { Num $_.$col }); $w = [double[]]($g.Group | ForEach-Object { [double]$_.words })
    $tot = ($w | Measure-Object -Sum).Sum; $m = 0; $hi = 0; $lo = 0
    for ($i = 0; $i -lt $v.Length; $i++) { $m += $v[$i] * $w[$i]; if ($v[$i] -ge $q75) { $hi += $w[$i] }; if ($v[$i] -le $q25) { $lo += $w[$i] } }
    $out[$g.Name] = @{ mean = $m / $tot; p10 = (Quantile $v 0.1); p90 = (Quantile $v 0.9); high = $hi / $tot; low = - $lo / $tot }
  }
  $out
}
$encs = [ordered]@{
  "pert V"         = (Agg "pert" "V")
  "pert A"         = (Agg "pert" "A")
  "emolit T"       = (Agg "emolit" "T")
  "litbert_base V" = (Agg "litbert_base" "V")
  "litbert_large V" = (Agg "litbert_large" "V")
  "fiction_seq V"  = (Agg "fiction_seq" "V")
}
"## Qwen vs encoders (Spearman over the common gold segments)"
$dimOf = @{ "V" = "valence"; "A" = "arousal"; "T" = "tension" }
foreach ($name in $encs.Keys) {
  $e = $encs[$name]; $dim = $dimOf[$name.Substring($name.Length - 1)]
  $common = @($q | Where-Object { $e.ContainsKey($_.segment) })
  $line = "$name vs Qwen $dim (n=$($common.Count)):"
  foreach ($agg in "mean", "p10", "p90", "low", "high") {
    $line += " $agg " + (F (Spearman ([double[]]($common | ForEach-Object { $_.$dim })) ([double[]]($common | ForEach-Object { $e[$_.segment][$agg] }))))
  }
  $line
}
"### cross: Qwen tension vs pert A mean / emolit T high; Qwen arousal vs emolit T high"
$common = @($q | Where-Object { $encs["emolit T"].ContainsKey($_.segment) })
"Qwen T ~ pert A mean: " + (F (Spearman ([double[]]($common | ForEach-Object { $_.tension })) ([double[]]($common | ForEach-Object { $encs["pert A"][$_.segment]["mean"] }))))
"Qwen T ~ pert V mean: " + (F (Spearman ([double[]]($common | ForEach-Object { $_.tension })) ([double[]]($common | ForEach-Object { $encs["pert V"][$_.segment]["mean"] }))))
"encoders on the same gold segments: pert A mean ~ emolit T high: " + (F (Spearman ([double[]]($common | ForEach-Object { $encs["pert A"][$_.segment]["mean"] })) ([double[]]($common | ForEach-Object { $encs["emolit T"][$_.segment]["high"] }))))
"### within-book Spearman Qwen vs encoder (mean agg), averaged over books"
foreach ($pair in @(("valence", "pert V", "mean"), ("arousal", "pert A", "mean"), ("arousal", "pert A", "p90"), ("tension", "emolit T", "high"), ("tension", "emolit T", "mean"))) {
  $vals = foreach ($g in ($common | Group-Object book)) { Spearman ([double[]]($g.Group | ForEach-Object { $_.($pair[0]) })) ([double[]]($g.Group | ForEach-Object { $encs[$pair[1]][$_.segment][$pair[2]] })) }
  "$($pair[0]) ~ $($pair[1]) $($pair[2]): " + (F ($vals | Measure-Object -Average).Average) + "  (" + (($vals | ForEach-Object { F $_ }) -join ", ") + ")"
}
"### book order: Qwen mean vs pert V mean (z over gold segments)"
foreach ($bk in $order) {
  $rs = @($common | Where-Object book -eq $bk)
  "$bk  Qwen V " + (F ($rs | Measure-Object valence -Average).Average) + "  pert V mean " + (F (($rs | ForEach-Object { $encs["pert V"][$_.segment]["mean"] }) | Measure-Object -Average).Average) +
  "  Qwen T " + (F ($rs | Measure-Object tension -Average).Average) + "  emolit T high " + (F (($rs | ForEach-Object { $encs["emolit T"][$_.segment]["high"] }) | Measure-Object -Average).Average) +
  "  Qwen A " + (F ($rs | Measure-Object arousal -Average).Average) + "  pert A mean " + (F (($rs | ForEach-Object { $encs["pert A"][$_.segment]["mean"] }) | Measure-Object -Average).Average)
}
"### biggest Qwen-vs-pert valence disagreements (rank difference)"
$rq = Ranks ([double[]]($common | ForEach-Object { $_.valence })); $re = Ranks ([double[]]($common | ForEach-Object { $encs["pert V"][$_.segment]["mean"] }))
$diff = 0..($common.Count - 1) | Sort-Object { - [math]::Abs($rq[$_] - $re[$_]) } | Select-Object -First 6
foreach ($i in $diff) { $r = $common[$i]; "  $($r.segment) Qwen V$($r.valence) rank $($rq[$i]) vs pert rank $($re[$i]): $($r.rationale)" }
"### biggest Qwen-vs-emolit tension disagreements"
$rq = Ranks ([double[]]($common | ForEach-Object { $_.tension })); $re = Ranks ([double[]]($common | ForEach-Object { $encs["emolit T"][$_.segment]["high"] }))
$diff = 0..($common.Count - 1) | Sort-Object { - [math]::Abs($rq[$_] - $re[$_]) } | Select-Object -First 6
foreach ($i in $diff) { $r = $common[$i]; "  $($r.segment) Qwen T$($r.tension) rank $($rq[$i]) vs emolit rank $($re[$i]): [$($r.tags)] $($r.rationale)" }




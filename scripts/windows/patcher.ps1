# Anvil Saga PL - source-only Windows patcher for Windows PowerShell 5.1.
# No Python, Go, Unity Editor, or binary shipped in the repository.
# Original implementation, based on the project's earlier Go patcher semantics.
param(
  [ValidateSet('install','uninstall')][string]$Action='install',
  [string]$GameDir='',
  [switch]$Apply,
  [switch]$Preview,
  [switch]$List,
  [switch]$NonInteractive
)
$ErrorActionPreference='Stop'
$utf8=New-Object System.Text.UTF8Encoding($false,$true)
$script:root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$script:tsv=Join-Path $script:root 'data\translation_pl.tsv'
function Fail([string]$message){throw $message}
function Need([byte[]]$bytes,[int]$o,[int]$n){if($o -lt 0 -or $n -lt 0 -or [long]$o+$n -gt $bytes.Length){Fail 'Uszkodzony lub nieobsługiwany zasób Unity'}}
function U32([byte[]]$b,[int]$o){Need $b $o 4;return [BitConverter]::ToUInt32($b,$o)}
function I32([byte[]]$b,[int]$o){Need $b $o 4;return [BitConverter]::ToInt32($b,$o)}
function BE32([byte[]]$b,[int]$o){Need $b $o 4;return [long](([long]$b[$o] -shl 24) -bor ([long]$b[$o+1] -shl 16) -bor ([long]$b[$o+2] -shl 8) -bor [long]$b[$o+3])}
function SetLE([byte[]]$b,[int]$o,[long]$n){Need $b $o 4;[Array]::Copy([BitConverter]::GetBytes([uint32]$n),0,$b,$o,4)}
function SetBE([byte[]]$b,[int]$o,[long]$n){Need $b $o 4;$b[$o]=[byte](($n -shr 24) -band 255);$b[$o+1]=[byte](($n -shr 16) -band 255);$b[$o+2]=[byte](($n -shr 8) -band 255);$b[$o+3]=[byte]($n -band 255)}
function Align([int]$n,[int]$a){return [int]([math]::Ceiling($n/$a)*$a)}
function ShaBytes([byte[]]$b){$hasher=[Security.Cryptography.SHA256]::Create();try{return ([BitConverter]::ToString($hasher.ComputeHash($b))).Replace('-','').ToLowerInvariant()}finally{$hasher.Dispose()}}
function ShaFile([string]$p){return ShaBytes ([IO.File]::ReadAllBytes($p))}
function SubBytes([byte[]]$b,[int]$start,[int]$length){Need $b $start $length;$r=New-Object byte[] $length;[Array]::Copy($b,$start,$r,0,$length);return ,$r}
function ParseAsset([byte[]]$raw){
 if($raw.Length -lt 32){Fail 'Zbyt krótki zasób Unity'}
 $declared=BE32 $raw 4;$ver=BE32 $raw 8;$off=[int](BE32 $raw 12)
 if($ver -ne 20){Fail "Nieobsługiwana wersja Unity SerializedFile $ver"}
 if($declared -ne $raw.Length){Fail 'Niezgodny rozmiar pliku Unity'}
 if($raw[16] -ne 0){Fail 'Nieobsługiwany big-endian Unity'}
 if($off -le 20 -or $off -ge $raw.Length -or $off -gt 134217728){Fail 'Nieprawidłowy offset danych Unity'}
 [byte[]]$meta=SubBytes $raw 0 $off
 $pos=20;$end=$pos;while($end -lt $meta.Length -and $meta[$end] -ne 0 -and $end - $pos -le 255){$end++}
 if($end -ge $meta.Length -or $end-$pos -gt 255){Fail 'Brak wersji Unity'}
 $pos=$end+1+4;Need $meta $pos 5;$tree=$meta[$pos];$pos++
 $nTypes=I32 $meta $pos;$pos+=4;if($nTypes -le 0 -or $nTypes -gt 100000){Fail 'Nieprawidłowa liczba typów'}
 $classes=New-Object 'System.Collections.Generic.List[int]'
 for($i=0;$i -lt $nTypes;$i++){
  Need $meta $pos 23;$cls=I32 $meta $pos;$classes.Add($cls);$pos+=7
  if($cls -eq 114){$pos+=16};$pos+=16
  if($tree -ne 0){Need $meta $pos 8;$nodes=I32 $meta $pos;$nbytes=I32 $meta ($pos+4)
   if($nodes -lt 0 -or $nodes -gt 1000000 -or $nbytes -lt 0 -or $nbytes -gt 100000000){Fail 'Błędne drzewo typów'}
   $pos += 8 + $nodes*24 + $nbytes;if($pos -gt $meta.Length){Fail 'Drzewo typów poza plikiem'}
  }
 }
 $count=I32 $meta $pos;$pos+=4;if($count -le 0 -or $count -gt 2000000){Fail 'Błędna liczba obiektów'}
 $objects=New-Object 'System.Collections.Generic.List[object]'
 for($i=0;$i -lt $count;$i++){
  $pos=Align $pos 4;Need $meta $pos 20
  $start=[long](U32 $meta ($pos+8));$size=[long](U32 $meta ($pos+12));$idx=I32 $meta ($pos+16)
  if($idx -lt 0 -or $idx -ge $classes.Count -or $start+$size -gt $raw.Length-$off){Fail 'Uszkodzona tablica obiektów Unity'}
  $objects.Add([pscustomobject]@{Start=$start;Size=$size;Class=$classes[$idx];MetaPos=$pos});$pos+=20
 }
 $target=$null
 foreach($o in $objects){
  if($o.Class -ne 49 -or $o.Size -lt 12){continue}
  $base=$off+[int]$o.Start;$nameLen=I32 $raw $base
  if($nameLen -le 0 -or $nameLen -gt 256 -or $nameLen+4 -gt $o.Size){continue}
  $name=[Text.Encoding]::UTF8.GetString($raw,$base+4,$nameLen)
  if($name -eq 'Locale'){if($null -ne $target){Fail 'Więcej niż jeden zasób Locale'};$target=$o}
 }
 if($null -eq $target){Fail 'Nie znaleziono TextAsset Locale'}
 $base=$off+[int]$target.Start;$nameLen=I32 $raw $base;$prefix=Align (4+$nameLen) 4
 if($prefix+4 -gt $target.Size){Fail 'Błędny nagłówek TextAsset Locale'}
 $txtlen=[int](U32 $raw ($base+$prefix))
 if($txtlen -gt $target.Size-$prefix-4){Fail 'Uszkodzona długość Locale'}
 $text=$utf8.GetString($raw,$base+$prefix+4,$txtlen).TrimStart([char]0xFEFF)
 $next=[long]::MaxValue
 foreach($o in $objects){if($o.Start -gt $target.Start -and $o.Start -lt $next){$next=$o.Start}}
 if($next -eq [long]::MaxValue){Fail 'Locale jest ostatnim obiektem Unity: nieobsługiwany format'}
 $span=[int]($next-$target.Start)
 if($target.Start+$target.Size -gt $next -or $span % 8 -ne 0){Fail 'Błędne wyrównanie obiektów'}
 for($i=($base+[int]$target.Size);$i -lt ($off+[int]$next);$i++){if($raw[$i] -ne 0){Fail 'Niezerowe bajty wyrównania obiektu Locale'}}
 return [pscustomobject]@{Raw=$raw;Meta=$meta;Off=$off;Objects=$objects;Target=$target;Prefix=(SubBytes $raw $base $prefix);Text=$text;Span=$span;Next=$next}
}
function RewriteAsset($p,[string]$text){
 [byte[]]$utf=$utf8.GetBytes($text);$body=New-Object IO.MemoryStream
 try{
  $body.Write($p.Prefix,0,$p.Prefix.Length)
  [byte[]]$len=[BitConverter]::GetBytes([uint32]$utf.Length);$body.Write($len,0,4)
  $body.Write($utf,0,$utf.Length)
  while(($body.Length % 4) -ne 0){$body.WriteByte(0)}
  [byte[]]$b=$body.ToArray()
 }finally{$body.Dispose()}
 $size=$b.Length;$span=Align $size 8;$delta=$span-$p.Span;$total=[long]$p.Raw.Length+$delta
 if($total -le 0 -or $total -gt 4294967295){Fail 'Przekroczono rozmiar obsługiwany przez Unity v20'}
 [byte[]]$meta=SubBytes $p.Meta 0 $p.Meta.Length
 SetLE $meta ($p.Target.MetaPos+12) $size
 foreach($o in $p.Objects){if($o.Start -gt $p.Target.Start){$n=[long]$o.Start+$delta;if($n -lt 0 -or $n -gt 4294967295){Fail 'Błędny offset obiektu'};SetLE $meta ($o.MetaPos+8) $n}}
 SetBE $meta 4 $total
 $stream=New-Object IO.MemoryStream
 try{
  $stream.Write($meta,0,$meta.Length)
  $stream.Write($p.Raw,$p.Off,[int]$p.Target.Start)
  $stream.Write($b,0,$b.Length)
  for($i=$b.Length;$i -lt $span;$i++){$stream.WriteByte(0)}
  $tail=$p.Off+[int]$p.Next
  $stream.Write($p.Raw,$tail,$p.Raw.Length-$tail)
  [byte[]]$result=$stream.ToArray()
 }finally{$stream.Dispose()}
 if($result.Length -ne $total){Fail 'Niezgodny rozmiar nowego zasobu'}
 $verify=ParseAsset $result
 if($verify.Text -cne $text){Fail 'Weryfikacja nowego tekstu nie powiodła się'}
 return ,$result
}
function SplitLocale([string]$line){
 $cols=New-Object 'System.Collections.Generic.List[string]';$buf=New-Object Text.StringBuilder;$q=$false
 foreach($ch in $line.ToCharArray()){
  if($ch -eq '"'){$q=!$q}
  if($ch -eq '_' -and !$q){$cols.Add($buf.ToString());[void]$buf.Clear()}
  else{[void]$buf.Append($ch)}
 }
 $cols.Add($buf.ToString())
 if($q){return ,@($line)};return ,$cols.ToArray()
}
function ReadTranslations([string]$path){
 if(!(Test-Path -LiteralPath $path -PathType Leaf)){Fail "Brak tabeli tłumaczenia: $path"}
 $text=[IO.File]::ReadAllText($path,$utf8).TrimStart([char]0xFEFF);$lines=$text -split "`n"
 if($lines[0].TrimEnd("`r") -cne "line`tkey_sha256`tpl"){Fail 'Niepoprawny nagłówek TSV'}
 $out=@{}
 for($i=1;$i -lt $lines.Count;$i++){
  $row=$lines[$i].TrimEnd("`r");if($row.Length -eq 0){continue}
  $f=$row.Split([char]"`t")
  if($f.Length -ne 3 -or $f[0] -cnotmatch '^\d+$' -or $f[1] -cnotmatch '^[0-9a-f]{64}$'){Fail "Niepoprawna tabela TSV w linii $($i+1)"}
  if($f[2].Contains("`r") -or $f[2].Contains("`n") -or $f[2].Contains("`t") -or $f[2].Contains('"')){Fail "Niedozwolony znak w tłumaczeniu $($f[0])"}
  $key=$f[0]+'|'+$f[1]
  if($out.ContainsKey($key)){Fail "Zduplikowany numer wiersza $($f[0])"};$out[$key]=$f[2]
 }
 return $out
}
function TokenMap([string]$s){
 $result=@{};$t=$s.Trim('"')
 foreach($m in [regex]::Matches($t,'<[^<>]+>|\{[^{}]+\}|\\n|#[A-Za-z][A-Za-z0-9_]*')){
  $v=$m.Value;if(!$result.ContainsKey($v)){$result[$v]=0};$result[$v]++
 }
 return $result
}
function CompareTokens([string]$en,[string]$pl,[int]$line){
 $a=TokenMap $en;$b=TokenMap $pl
 foreach($k in @($a.Keys)+@($b.Keys)){
  if([int]$a[$k] -ne [int]$b[$k]){Fail "Różne tagi lub znaczniki w rekordzie $line ($k)"}
 }
}
function Translate($asset,[hashtable]$translations){
 $lines=$asset.Text -split "`n"; $sourceCounts=@{}
 for($i=0;$i -lt $lines.Count;$i++){
  $c=SplitLocale $lines[$i];if($c.Count -ne 7){continue}
  $h=ShaBytes ($utf8.GetBytes($c[0]));if(!$sourceCounts.ContainsKey($h)){$sourceCounts[$h]=0};$sourceCounts[$h]++
 }
 $variants=@{}
 foreach($k in $translations.Keys){
  $v=$translations[$k];if([string]::IsNullOrWhiteSpace($v)){continue}
  $h=($k -split '\|',2)[1];if(!$variants.ContainsKey($h)){$variants[$h]=@{}};$variants[$h][$v]=1
 }
 $unique=@{}
 foreach($h in $variants.Keys){$vs=@($variants[$h].Keys);if($sourceCounts[$h] -eq 1 -and $vs.Count -eq 1){$unique[$h]=$vs[0]}}
 $matched=0;$total=0;$out=New-Object 'System.Collections.Generic.List[string]'
 for($i=0;$i -lt $lines.Count;$i++){
  $c=SplitLocale $lines[$i];if($c.Count -ne 7){$out.Add($lines[$i]);continue}
  $total++;$h=ShaBytes ($utf8.GetBytes($c[0]));$key=([string]($i+1))+'|'+$h
  $pl='';if($translations.ContainsKey($key)){$pl=$translations[$key]}
  if([string]::IsNullOrWhiteSpace($pl) -and $unique.ContainsKey($h)){$pl=$unique[$h]}
  if(![string]::IsNullOrWhiteSpace($pl)){
   CompareTokens $c[1] $pl ($i+1)
   $c[2]=if($pl.Contains('_')){'"'+$pl+'"'}else{$pl};$matched++
  }else{$c[2]=$c[1]}
  $out.Add(($c -join '_'))
 }
 if($total -le 100 -or $matched -ne $total){Fail "Niekompletne dopasowanie: $matched/$total"}
 return [pscustomobject]@{Text=($out -join "`n");Matched=$matched;Total=$total}
}
function ReadState([string]$asset,[string]$backup,[string]$state){
 if(!(Test-Path -LiteralPath $backup -PathType Leaf) -or !(Test-Path -LiteralPath $state -PathType Leaf)){Fail 'Brak kompletnej kopii bezpieczeństwa i stanu instalacji'}
 $s=[IO.File]::ReadAllText($state,$utf8)|ConvertFrom-Json
 if($s.schema -ne 1 -or $s.original_sha256 -cnotmatch '^[0-9a-f]{64}$' -or $s.installed_sha256 -cnotmatch '^[0-9a-f]{64}$'){Fail 'Niepoprawny stan instalacji'}
 if((ShaFile $backup) -cne $s.original_sha256){Fail 'Niezgodna kopia oryginału'}
 if((ShaFile $asset) -cne $s.installed_sha256){Fail 'Zasób gry zmieniony po instalacji: odmowa nadpisania'}
 return $s
}
function AtomicWrite([string]$file,[byte[]]$bytes){
  # Windows PowerShell 5.1 / .NET Framework may reject a null backup path
  # passed to File.Replace(). Use a unique file alongside the destination.
  # This is NOT the persistent, verified *.original.bak mod backup.
  $nonce=[guid]::NewGuid().ToString('N')
  $temp=$file+'.tmp.'+$nonce
  $previous=$file+'.previous.'+$nonce+'.tmp'
  [IO.File]::WriteAllBytes($temp,$bytes)
  $success=$false
  try{
    if([IO.File]::Exists($file)){
      [IO.File]::Replace($temp,$file,$previous)
    }else{
      [IO.File]::Move($temp,$file)
    }
    $success=$true
  }finally{
    if([IO.File]::Exists($temp)){[IO.File]::Delete($temp)}
    if($success -and [IO.File]::Exists($previous)){
      try{[IO.File]::Delete($previous)}
      catch{Write-Warning "Nie można usunąć pomocniczej kopii: $previous"}
    }
    # On a failed replace keep the previous-file copy (if created)
    # rather than silently deleting a possible recovery path.
  }
}
function Install([string]$game,[bool]$apply){
 $asset=Join-Path $game 'Anvil Saga_Data\resources.assets'
 if(!(Test-Path -LiteralPath $asset -PathType Leaf)){Fail "Brak resources.assets: $asset"}
 $backup=$asset+'.anvil-saga-pl.original.bak';$state=$asset+'.anvil-saga-pl.state.json'
 $source=$asset;$existing=$false
 if(Test-Path -LiteralPath $state -PathType Leaf){$null=ReadState $asset $backup $state;$source=$backup;$existing=$true}
 else{
  if(Test-Path -LiteralPath $backup){Fail 'Kopia bez pliku stanu — odmowa nadpisania'}
  if(Test-Path -LiteralPath ($asset+'.bak')){Fail 'Wykryto możliwy inny mod: resources.assets.bak'}
 }
 [byte[]]$raw=[IO.File]::ReadAllBytes($source);$p=ParseAsset $raw
 $trans=ReadTranslations $script:tsv;$t=Translate $p $trans;$hash=ShaBytes $raw
 Write-Host "Dopasowano $($t.Matched)/$($t.Total) rekordów; oryginalny SHA256 $hash"
 if(!$apply){Write-Host 'WERYFIKACJA: pliki gry nie zostały jeszcze zmienione.';return}
 [byte[]]$patch=RewriteAsset $p $t.Text
 $st=[ordered]@{schema=1;original_sha256=$hash;installed_sha256=(ShaBytes $patch);matched=$t.Matched;total=$t.Total}
 [byte[]]$stateBytes=$utf8.GetBytes(($st|ConvertTo-Json -Compress))
 [byte[]]$previous=$null;if($existing){$previous=[IO.File]::ReadAllBytes($asset)}
 if(!$existing){[IO.File]::Copy($asset,$backup,$false);if((ShaFile $backup) -cne $hash){Fail 'Niepowodzenie weryfikacji kopii bezpieczeństwa'}}
 try{
  AtomicWrite $asset $patch
  AtomicWrite $state $stateBytes
 }catch{
  try{AtomicWrite $asset $(if($existing){$previous}else{$raw})}catch{Write-Warning 'Niepowodzenie przywrócenia zasobu; kopia bezpieczeństwa pozostała'}
  if(!$existing -and (ShaFile $asset) -ceq $hash){[IO.File]::Delete($backup)}
  throw
 }
 Write-Host 'ZAINSTALOWANO. W grze wybierz drugi język (Русский).'
}
function Uninstall([string]$game,[bool]$apply){
 $asset=Join-Path $game 'Anvil Saga_Data\resources.assets';$backup=$asset+'.anvil-saga-pl.original.bak';$state=$asset+'.anvil-saga-pl.state.json'
 $s=ReadState $asset $backup $state
 if(!$apply){Write-Host 'WERYFIKACJA: kopia oryginału jest poprawna, przywrócenie możliwe.';return}
 AtomicWrite $asset ([IO.File]::ReadAllBytes($backup))
 if((ShaFile $asset) -cne $s.original_sha256){Fail 'Niezgodny zasób po przywróceniu; kopia zachowana'}
 [IO.File]::Delete($state);[IO.File]::Delete($backup)
 Write-Host 'ODINSTALOWANO. Oryginał przywrócony.'
}
function GameCandidates {
 $roots=New-Object 'System.Collections.Generic.List[string]'
 if($env:STEAM_PATH){$roots.Add($env:STEAM_PATH)}
 foreach($k in @('HKCU:\Software\Valve\Steam','HKLM:\SOFTWARE\WOW6432Node\Valve\Steam','HKLM:\SOFTWARE\Valve\Steam')){
  try{$p=Get-ItemProperty -Path $k -ErrorAction Stop
   foreach($v in @('SteamPath','InstallPath')){if($p.$v){$roots.Add([string]$p.$v)}}
  }catch{}
 }
 if(${env:ProgramFiles(x86)}){$roots.Add((Join-Path ${env:ProgramFiles(x86)} 'Steam'))}
 if($env:ProgramFiles){$roots.Add((Join-Path $env:ProgramFiles 'Steam'))}
 $paths=New-Object 'System.Collections.Generic.List[string]';$seen=@{}
 foreach($root in $roots){
  if(!(Test-Path -LiteralPath $root -PathType Container)){continue}
  $libraries=New-Object 'System.Collections.Generic.List[string]';$libraries.Add($root)
  foreach($vdf in @((Join-Path $root 'config\libraryfolders.vdf'),(Join-Path $root 'steamapps\libraryfolders.vdf'))){
   if(!(Test-Path -LiteralPath $vdf -PathType Leaf)){continue}
   $body=[IO.File]::ReadAllText($vdf)
   foreach($m in [regex]::Matches($body,'"path"\s*"([^"]+)"','IgnoreCase')){$libraries.Add($m.Groups[1].Value.Replace('\\','\'))}
  }
  foreach($lib in $libraries){
   $apps=Join-Path $lib 'steamapps';if(!(Test-Path -LiteralPath $apps -PathType Container)){continue}
   $names=New-Object 'System.Collections.Generic.List[string]';$names.Add('Anvil Saga')
   $manifest=Join-Path $apps 'appmanifest_1587540.acf'
   if(Test-Path -LiteralPath $manifest -PathType Leaf){$m=[regex]::Match([IO.File]::ReadAllText($manifest),'"installdir"\s*"([^"]+)"','IgnoreCase');if($m.Success){$names.Add($m.Groups[1].Value)}}
   foreach($name in $names){$dir=Join-Path (Join-Path $apps 'common') $name
    if(Test-Path -LiteralPath (Join-Path $dir 'Anvil Saga_Data\resources.assets') -PathType Leaf){
     $full=[IO.Path]::GetFullPath($dir);if(!$seen.ContainsKey($full)){$seen[$full]=1;$paths.Add($full)}
    }
   }
  }
 }
 return $paths.ToArray()
}
function Normalize([string]$path){
 $p=$path.Trim().Trim('"');$p=$p -replace '(?i)[\\/]Anvil Saga_Data[\\/]resources\.assets$','';$p=$p -replace '(?i)[\\/]Anvil Saga_Data$','';return $p.TrimEnd([char[]]@('\','/'))
}
function Main {
 if($Apply -and $Preview){Fail 'Nie używaj jednocześnie -Apply i -Preview'}
 $found=@(GameCandidates)
 if($List){foreach($p in $found){Write-Host $p};return}
 $game=$null
 if($GameDir){$game=Normalize $GameDir}
 elseif($env:ANVIL_SAGA_GAME_DIR){$game=Normalize $env:ANVIL_SAGA_GAME_DIR}
 elseif($NonInteractive){
  if($found.Count -ne 1){Fail 'Wskaż jedną instalację przez -GameDir albo ANVIL_SAGA_GAME_DIR'}
  $game=$found[0]
 }
 else{
  if($found.Count -eq 0){
   Write-Host 'Nie znaleziono Anvil Saga automatycznie.'
   $typed=Read-Host 'Podaj katalog gry (Q - anuluj)'
   if($typed -match '^[Qq]$'){Write-Host 'Anulowano.';return}
   $game=Normalize $typed
  }else{
   Write-Host 'Znalezione instalacje Anvil Saga:'
   for($i=0;$i -lt $found.Count;$i++){Write-Host ('  '+($i+1)+'. '+$found[$i])}
   $prompt='Wybierz numer, M - własna ścieżka, Q - anuluj'
   if($found.Count -eq 1){$prompt+=' [Enter = 1]'}
   $choice=Read-Host $prompt
   if(!$choice -and $found.Count -eq 1){$choice='1'}
   if($choice -match '^[Qq]$'){Write-Host 'Anulowano.';return}
   if($choice -match '^\d+$' -and [long]$choice -ge 1 -and [long]$choice -le $found.Count){
    $game=$found[[int]$choice-1]
   }elseif($choice -match '^[Mm]$'){
    $typed=Read-Host 'Podaj katalog gry lub ścieżkę resources.assets (Q - anuluj)'
    if($typed -match '^[Qq]$'){Write-Host 'Anulowano.';return}
    $game=Normalize $typed
   }else{
    # Pozwól również wkleić ścieżkę bez wybierania M.
    $game=Normalize $choice
   }
  }
 }
 # Ścieżkę można poprawić bez ponownego uruchamiania skryptu.
 while(!$game -or !(Test-Path -LiteralPath (Join-Path $game 'Anvil Saga_Data\resources.assets') -PathType Leaf)){
  if($NonInteractive){Fail "Niepoprawna ścieżka do Anvil Saga: $game"}
  Write-Host "Nie znaleziono pliku Anvil Saga_Data\resources.assets w katalogu: $game" -ForegroundColor Yellow
  $typed=Read-Host 'Wpisz poprawny katalog gry lub ścieżkę resources.assets (Q - anuluj)'
  if($typed -match '^[Qq]$'){Write-Host 'Anulowano.';return}
  $game=Normalize $typed
 }
 if(Get-Process -Name 'Anvil Saga','AnvilSaga' -ErrorAction SilentlyContinue){Fail 'Gra Anvil Saga jest uruchomiona. Zamknij ją'}
 Write-Host "Katalog gry: $game"
 if($Action -eq 'install'){Install $game $false}else{Uninstall $game $false}
 # Domyślnie: tryb interaktywny przechodzi do instalacji / odinstalowania.
 # -Preview wymusza brak zapisu. Automatyzacja -NonInteractive nadal wymaga -Apply.
 $doApply=(!$Preview -and (!$NonInteractive -or $Apply))
 if(!$doApply){Write-Host 'PODGLĄD: żadnych zmian nie zapisano.';return}
 if(!$NonInteractive){
  $operation=if($Action -eq 'install'){'zainstalować spolszczenie'}else{'przywrócić oryginalne pliki gry'}
  $confirmation=Read-Host "Czy $operation? [T/n; Enter = TAK]"
  if($confirmation -and $confirmation -notmatch '^(?i:t|tak|y|yes)$'){
   Write-Host 'Anulowano. Nie dokonano zmian.'
   return
  }
 }
 Write-Host 'Wykonuję operację na wskazanym katalogu gry...'
 if($Action -eq 'install'){Install $game $true}else{Uninstall $game $true}
}
try{Main;exit 0}catch{Write-Host "BŁĄD: $($_.Exception.Message)" -ForegroundColor Red;exit 1}

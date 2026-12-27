#!/usr/bin/env perl
# Anvil Saga PL - source-only Linux installer (Perl core modules only).
# Independently implemented from the project's earlier own Go/Python patchers.
use strict;
use warnings;
use utf8;
use Encode qw(encode decode FB_CROAK);
use Digest::SHA qw(sha256_hex);
use JSON::PP;
use File::Spec;
use File::Copy qw(copy);
use File::Basename qw(dirname);
use Fcntl qw(:DEFAULT);
use Cwd qw(abs_path);
binmode STDOUT, ':encoding(UTF-8)';
binmode STDERR, ':encoding(UTF-8)';

sub fail { die "BŁĄD: $_[0]\n" }
sub slurp { my ($file)=@_; open my $h,'<:raw',$file or fail("Nie można otworzyć $file: $!"); local $/; my $b=<$h>; close $h; return $b }
sub put { my ($p,$bytes)=@_; open my $h,'>:raw',$p or fail("Nie można zapisać $p: $!"); print {$h} $bytes or fail("Błąd zapisu $p: $!"); close $h or fail("Błąd zamykania $p: $!") }
sub sha_file {sha256_hex(slurp($_[0]))}
sub al {my ($x,$n)=@_; return int(($x+$n-1)/$n)*$n}
sub safe {my ($s,$p,$n)=@_; fail('Niepoprawna granica danych Unity') if $p<0 || $n<0 || $p+$n>length($s)}
sub u32 {my ($s,$p)=@_;safe($s,$p,4);return unpack('V',substr($s,$p,4))}
sub i32 {my ($s,$p)=@_;my $v=u32($s,$p);return $v>=0x80000000?$v-4294967296:$v}
sub be32 {my ($s,$p)=@_;safe($s,$p,4);return unpack('N',substr($s,$p,4))}
sub replace_u32 {substr($_[0],$_[1],4,pack('V',$_[2]))}
sub replace_be32 {substr($_[0],$_[1],4,pack('N',$_[2]))}
sub check_utf8 { eval { decode('UTF-8',$_[0],FB_CROAK) } // fail('Nieprawidłowy UTF-8 w zasobie lub tabeli') }
sub parse_asset {
 my ($raw)=@_;
 fail('Zbyt krótki zasób Unity') if length($raw)<32;
 my ($total,$version,$dataoff)=(be32($raw,4),be32($raw,8),be32($raw,12));
 fail("Nieobsługiwana wersja Unity SerializedFile $version (oczekiwano v20)") unless $version==20;
 fail('Niezgodny rozmiar pliku Unity') unless $total==length($raw);
 fail('Nieobsługiwany big-endian Unity') if ord(substr($raw,16,1))!=0;
 fail('Błędne przesunięcie danych') unless $dataoff>20 && $dataoff<length($raw) && $dataoff<128*1024*1024;
 my $meta=substr($raw,0,$dataoff);my $pos=20;
 my $verend=index($meta,"\0",$pos);fail('Brak wersji Unity') if $verend<0 || $verend-$pos>255;
 $pos=$verend+1+4;safe($meta,$pos,5);
 my $tree=ord(substr($meta,$pos,1));$pos++;
 my $numtypes=i32($meta,$pos);$pos+=4;
 fail('Błędna liczba typów') unless $numtypes>0 && $numtypes<100000;
 my @classes;
 for (1..$numtypes) {
  safe($meta,$pos,23);my $cls=i32($meta,$pos);push @classes,$cls;
  $pos+=7; $pos+=16 if $cls==114; $pos+=16;
  if ($tree) {
   safe($meta,$pos,8);my ($nodes,$nbytes)=(i32($meta,$pos),i32($meta,$pos+4));
   fail('Niepoprawna tablica typów') if $nodes<0||$nodes>1000000||$nbytes<0||$nbytes>100000000;
   $pos+=8+$nodes*24+$nbytes; fail('Typy poza metadanymi') if $pos>length($meta);
  }
 }
 my $count=i32($meta,$pos);$pos+=4;
 fail('Niepoprawna liczba obiektów') unless $count>0 && $count<2000000;
 my @obj;
 for (1..$count) {
  $pos=al($pos,4);safe($meta,$pos,20);
  my ($start,$size,$idx)=(u32($meta,$pos+8),u32($meta,$pos+12),i32($meta,$pos+16));
  fail('Nieprawidłowy typ obiektu') if $idx<0 || $idx>=@classes;
  fail('Obiekt poza plikiem') if $start+$size>length($raw)-$dataoff;
  push @obj, {start=>$start,size=>$size,cls=>$classes[$idx],pos=>$pos};$pos+=20;
 }
 my @targets;
 for my $o (@obj) {
  next unless $o->{cls}==49 && $o->{size}>=12;
  my $base=$dataoff+$o->{start};my $len=i32($raw,$base);
  next unless $len>0 && $len<=256 && $len+4<=$o->{size};
  push @targets,$o if substr($raw,$base+4,$len) eq 'Locale';
 }
 fail('Oczekiwano dokładnie jednego obiektu Locale') unless @targets==1;
 my $target=$targets[0];my $base=$dataoff+$target->{start};
 my $namelen=i32($raw,$base);my $prefixlen=al(4+$namelen,4);
 fail('Uszkodzony TextAsset Locale') if $prefixlen+4>$target->{size};
 my $textlen=u32($raw,$base+$prefixlen);
 fail('Niepoprawna długość tekstu Locale') if $textlen>$target->{size}-$prefixlen-4;
 my $textbytes=substr($raw,$base+$prefixlen+4,$textlen);
 my $text=check_utf8($textbytes);$text=~s/^\x{FEFF}//;
 my @starts=sort {$a<=>$b} map {$_->{start}} grep {$_->{start}>$target->{start}} @obj;
 fail('Locale jest ostatnim obiektem Unity: nieobsługiwany format') unless @starts;
 my $next=$starts[0];my $span=$next-$target->{start};
 fail('Nakładające się obiekty') if $target->{start}+$target->{size}>$next;
 fail('Błędne wyrównanie Locale') if $span%8;
 my $padding=substr($raw,$base+$target->{size},$span-$target->{size});
 fail('Niezerowe bajty wyrównania') if $padding =~ /[^\x00]/;
 return {raw=>$raw,meta=>$meta,dataoff=>$dataoff,obj=>\@obj,target=>$target,
         nameprefix=>substr($raw,$base,$prefixlen),text=>$text,span=>$span,next=>$next};
}
sub rewrite_asset {
 my ($p,$newtext)=@_;
 my $utf=encode('UTF-8',$newtext);
 my $body=$p->{nameprefix}.pack('V',length($utf)).$utf;
 $body.="\0"x(al(length($body),4)-length($body));
 my $size=length($body);my $span=al($size,8);my $delta=$span-$p->{span};
 my $total=length($p->{raw})+$delta;
 fail('Wynikowy plik przekracza możliwości v20') if $total<=0 || $total>0xffffffff;
 my $meta=$p->{meta};my $t=$p->{target};replace_u32($meta,$t->{pos}+12,$size);
 for my $o (@{$p->{obj}}) {
  next unless $o->{start}>$t->{start};
  my $offset=$o->{start}+$delta;fail('Błędny offset obiektu') if $offset<0 || $offset>0xffffffff;
  replace_u32($meta,$o->{pos}+8,$offset);
 }
 replace_be32($meta,4,$total);
 my $res=$meta.substr($p->{raw},$p->{dataoff},$t->{start}).$body.("\0"x($span-$size)).substr($p->{raw},$p->{dataoff}+$p->{next});
 fail('Błędny rozmiar nowego zasobu') unless length($res)==$total;
 my $verify=parse_asset($res);fail('Weryfikacja nowego tekstu nie przeszła') if $verify->{text} ne $newtext;
 return $res;
}
sub split_locale {
 my ($line)=@_;my @col;my $buf='';my $quoted=0;
 for my $ch (split(//,$line)) {
  $quoted=!$quoted if $ch eq '"';
  if ($ch eq '_' && !$quoted) {push @col,$buf;$buf=''}else{$buf.=$ch}
 }
 push @col,$buf;return $quoted?($line):@col;
}
sub read_translations {
 my ($file)=@_; my $body=check_utf8(slurp($file));
 $body=~s/^\x{FEFF}//;my @rows=split(/\n/,$body,-1);
 my $header=shift @rows; $header=~s/\r$//;
 fail('Niepoprawny nagłówek TSV') unless $header eq "line\tkey_sha256\tpl";
 my %translations;
 for my $row (@rows){$row=~s/\r$//;next if $row eq '';
  my @f=split(/\t/,$row,-1);fail('Niepoprawna liczba kolumn TSV') unless @f==3;
  fail('Niepoprawny wiersz TSV') unless $f[0]=~/^\d+$/ && $f[1]=~/^[0-9a-f]{64}$/;
  fail("Niedozwolony znak w tłumaczeniu $f[0]") if $f[2]=~/[\r\n\t"]/;
  my $id="$f[0]|$f[1]";fail("Duplikat wiersza $f[0]") if exists $translations{$id};
  $translations{$id}=$f[2];
 }
 return \%translations;
}
sub tokens {my ($text)=@_; $text=~s/^"|"$//g;my %m;while ($text=~/(<[^<>]+>|\{[^{}]+\}|\\n|\#[A-Za-z][A-Za-z0-9_]*)/g){$m{$1}++}return \%m}
sub compare_tokens {my ($a,$b,$n)=@_;my ($aa,$bb)=(tokens($a),tokens($b));for my $k(keys(%$aa),keys(%$bb)){fail("Różne znaczniki w rekordzie $n: $k") if ($aa->{$k}//0)!=($bb->{$k}//0)}}
sub translate_locale {
 my ($text,$trans)=@_;my @rows=split(/\n/,$text,-1);my (%counts,%vals);
 for my $line (@rows) {my @c=split_locale($line);$counts{sha256_hex(encode('UTF-8',$c[0]))}++ if @c==7}
 for my $key(keys %$trans){my ($n,$sha)=split(/\|/,$key,2);$vals{$sha}{$trans->{$key}}=1 if $trans->{$key}=~/\S/}
 my %unique;
 for my $sha(keys %vals){my @values=keys %{$vals{$sha}}; $unique{$sha}=$values[0] if ($counts{$sha}//0)==1 && @values==1}
 my ($matched,$total)=(0,0);my @out;
 for my $i(0..$#rows){my @c=split_locale($rows[$i]);if(@c!=7){push @out,$rows[$i];next}
  $total++; my $sha=sha256_hex(encode('UTF-8',$c[0]));my $pl=$trans->{($i+1)."|$sha"}//$unique{$sha}//'';
  if($pl=~/\S/){compare_tokens($c[1],$pl,$i+1);$c[2]=index($pl,'_')>=0?'"'.$pl.'"':$pl;$matched++}else{$c[2]=$c[1]}
  push @out,join('_',@c)
 }
 fail("Niewystarczająca liczba rekordów: $total") if $total<=100;
 fail("Niepełne dopasowanie: $matched/$total") if $matched!=$total;
 return (join("\n",@out),$matched,$total);
}
sub state_valid {
 my ($asset,$backup,$statepath)=@_;
 fail('Niepełny stan instalacji (brak kopii lub JSON)') unless -f $backup && -f $statepath;
 my $s=eval {decode_json(slurp($statepath))};fail('Niepoprawny plik stanu JSON') unless ref($s) eq 'HASH';
 fail('Niewłaściwy format stanu instalacji') unless ($s->{schema}//0)==1 && ($s->{original_sha256}//'')=~/^[0-9a-f]{64}$/ && ($s->{installed_sha256}//'')=~/^[0-9a-f]{64}$/;
 fail('Niezgodny SHA256 oryginalnej kopii') if sha_file($backup) ne $s->{original_sha256};
 fail('Plik gry został zmodyfikowany przez inny program') if sha_file($asset) ne $s->{installed_sha256};
 return $s;
}
sub write_atomically {
 my ($file,$blob)=@_;my $temp=$file.'.tmp.'.$$;
 fail('Tymczasowy plik już istnieje') if -e $temp;
 put($temp,$blob);my $mode=(stat($file))[2];chmod($mode&0777,$temp) if defined $mode;
 rename($temp,$file) or fail("Nie udało się podmienić $file: $!");
}
sub install {
 my ($game,$tsv,$apply)=@_;
 my $asset=File::Spec->catfile($game,'Anvil Saga_Data','resources.assets');fail('Nie znaleziono resources.assets') unless -f $asset;
 my ($bak,$state)=($asset.'.anvil-saga-pl.original.bak',$asset.'.anvil-saga-pl.state.json');
 my $source=$asset;my $existing=0;
 if(-e $state){state_valid($asset,$bak,$state);$source=$bak;$existing=1}
 else{fail('Kopia oryginału bez pliku stanu — odmowa nadpisania') if -e $bak;
      fail('Wykryto możliwy inny mod: resources.assets.bak') if -e $asset.'.bak'}
 my $raw=slurp($source);my $parsed=parse_asset($raw);my $trans=read_translations($tsv);
 my ($newtext,$matched,$total)=translate_locale($parsed->{text},$trans);
 my $sha=sha256_hex($raw);
 print "Dopasowano $matched/$total rekordów; oryginalny SHA256 $sha\n";
 if(!$apply){print "PODGLĄD: pliki gry nie zostały zmienione.\n";return}
 my $result=rewrite_asset($parsed,$newtext);
 my $newstate=encode_json({schema=>1,original_sha256=>$sha,installed_sha256=>sha256_hex($result),matched=>$matched,total=>$total});
 my $oldinstalled=$existing?slurp($asset):undef;
 if(!$existing){sysopen(my $out,$bak,O_WRONLY|O_CREAT|O_EXCL,0600) or fail("Nie można utworzyć kopii bezpieczeństwa: $!"); binmode $out;print {$out} $raw or fail('Błąd zapisu kopii');close($out) or fail('Błąd zamykania kopii');fail('Nieprawidłowa kopia bezpieczeństwa') if sha_file($bak) ne $sha}
 eval {write_atomically($asset,$result);write_atomically($state,$newstate);1} or do {
  my $err=$@;eval {write_atomically($asset,$existing?$oldinstalled:$raw)};
  unlink($bak) if !$existing && sha_file($asset) eq $sha;
  fail("Błąd instalacji i próba przywrócenia zasobu: $err");
 };
 print "ZAINSTALOWANO. W grze wybierz drugi język (Русский).\n";
}
sub uninstall {
 my ($game,$apply)=@_;
 my $asset=File::Spec->catfile($game,'Anvil Saga_Data','resources.assets');
 my ($bak,$state)=($asset.'.anvil-saga-pl.original.bak',$asset.'.anvil-saga-pl.state.json');
 my $s=state_valid($asset,$bak,$state);
 if(!$apply){print "PODGLĄD: kopia oryginału poprawna, przywrócenie możliwe.\n";return}
 write_atomically($asset,slurp($bak));fail('Weryfikacja odinstalowania nie powiodła się') if sha_file($asset) ne $s->{original_sha256};
 unlink($state) or fail("Przywrócono grę, ale nie można usunąć pliku stanu: $!");
 unlink($bak) or fail("Przywrócono grę, ale nie można usunąć kopii: $!");
 print "ODINSTALOWANO. Oryginał przywrócony.\n";
}
sub game_dirs {
 my @roots=defined($ENV{STEAM_PATH}) && length($ENV{STEAM_PATH})
  ? ($ENV{STEAM_PATH})
  : ("$ENV{HOME}/.steam/debian-installation", "$ENV{HOME}/.local/share/Steam", "$ENV{HOME}/.steam/steam", "$ENV{HOME}/.var/app/com.valvesoftware.Steam/.local/share/Steam");
 my (%seen,%libseen,@found);
 for my $root (@roots){next unless -d $root;my @libs=($root);
  for my $f("$root/config/libraryfolders.vdf","$root/steamapps/libraryfolders.vdf"){
   next unless -f $f;my $t=eval {check_utf8(slurp($f))};next unless defined $t;
   while($t=~/"path"\s*"([^"]+)"/ig){my $q=$1;$q =~ s/\\\\/\\/g;push @libs,$q}
  }
  for my $lib(@libs){next if $libseen{$lib}++;my $apps="$lib/steamapps";next unless -d $apps;
   my @names=('Anvil Saga');my $manifest="$apps/appmanifest_1587540.acf";
   if(-f $manifest){my $t=eval{check_utf8(slurp($manifest))};push @names,$1 if defined($t) && $t =~ /"installdir"\s*"([^"]+)"/i}
   for my $name(@names){my $game="$apps/common/$name";next unless -f "$game/Anvil Saga_Data/resources.assets";
    my $real=abs_path($game)||$game;push @found,$real unless $seen{$real}++}
  }
 }
 return @found;
}
sub normalize {
 my ($path)=@_;$path=~s/^\s+|\s+$//g;$path=~s/^"|"$//g;$path=~s{[\\/]+$}{};
 $path =~ s{[\\/]+Anvil Saga_Data[\\/]resources\.assets$}{}i;
 $path =~ s{[\\/]+Anvil Saga_Data$}{}i;
 return $path;
}
sub game_running {
 for my $file(glob('/proc/[0-9]*/comm')){open my $fh,'<',$file or next;my $name=<$fh>//'';close $fh;
  return 1 if $name=~/^anvil\s*saga/i}
 return 0;
}
sub main {
 my $mode=shift(@ARGV)//'';fail('Użycie: patcher.pl install|uninstall [--list] [--game-dir PATH] [--apply] [--non-interactive]') unless $mode eq 'install'||$mode eq 'uninstall';
 my ($custom,$apply,$list,$quiet)=(undef,0,0,0);
 while(@ARGV){my $arg=shift @ARGV;
  if($arg eq '--game-dir'){fail('Brak ścieżki po --game-dir') unless @ARGV;$custom=shift @ARGV}
  elsif($arg eq '--apply'){$apply=1}
  elsif($arg eq '--list'){$list=1}
  elsif($arg eq '--non-interactive'){$quiet=1}
  else{fail("Nieznana opcja: $arg")}
 }
 my @found=game_dirs();if($list){print "$_\n" for @found;return}
 my $game;
 if(defined $custom){$game=normalize($custom)}
 elsif(defined $ENV{ANVIL_SAGA_GAME_DIR} && $ENV{ANVIL_SAGA_GAME_DIR} ne ''){$game=normalize($ENV{ANVIL_SAGA_GAME_DIR})}
 elsif($quiet){fail('Wiele wykrytych instalacji: podaj --game-dir') if @found>1;fail('Nie znaleziono gry: podaj --game-dir') if @found==0;$game=$found[0]}
 else{
  if(@found){print "Znalezione instalacje Anvil Saga:\n";for my $i(0..$#found){print (($i+1).". $found[$i]\n")}}
  else{print "Nie znaleziono Anvil Saga automatycznie.\n"}
  print "Wpisz numer, M — własna ścieżka, Q — anuluj",(@found==1?' [Enter = 1]':''),": ";
  my $ans=<STDIN>;fail('Anulowano') unless defined $ans;chomp $ans;
  $ans='1' if $ans eq '' && @found==1;
  fail('Anulowano') if lc($ans) eq 'q';
  if($ans=~/^\d+$/ && $ans>=1 && $ans<=@found){$game=$found[$ans-1]}
  else{print "Podaj pełny katalog gry: ";$game=<STDIN>;fail('Brak ścieżki') unless defined $game;chomp $game;$game=normalize($game)}
 }
 fail('Niepoprawny katalog gry') unless -f "$game/Anvil Saga_Data/resources.assets";
 fail('Gra jest uruchomiona, zamknij ją') if game_running();
 my $scriptdir=dirname(abs_path(__FILE__));my $tsv=File::Spec->catfile($scriptdir,'..','..','data','translation_pl.tsv');
 fail("Brak tabeli tłumaczeń: $tsv") unless -f $tsv;
 print "Katalog gry: $game\n";
 if(!$quiet && !$apply){print "Podgląd operacji (bez zapisu)...\n"}
 if($mode eq 'install'){install($game,$tsv,0)}else{uninstall($game,0)}
 return unless $apply;
 unless($quiet){print "Potwierdź zmianę zasobu gry (TAK): ";my $ans=<STDIN>//'';chomp $ans;return unless lc($ans) eq 'tak'}
 if($mode eq 'install'){install($game,$tsv,1)}else{uninstall($game,1)}
}
eval {main();1} or do {my $err=$@;print STDERR $err;exit 1};

package main

import (
	"bufio"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/michal-orski/anvil-saga-pl/internal/patcher"
	"github.com/michal-orski/anvil-saga-pl/internal/steam"
)

func main() { os.Exit(run()) }
func run() int {
	if len(os.Args) < 2 || (os.Args[1] != "install" && os.Args[1] != "uninstall") {
		fmt.Fprintln(os.Stderr, "Użycie: anvil-saga-pl install|uninstall [--list] [--game-dir KATALOG] [--apply] [--non-interactive]")
		return 2
	}
	action := os.Args[1]
	fs := flag.NewFlagSet(action, flag.ContinueOnError)
	gameDir := fs.String("game-dir", "", "Katalog gry")
	list := fs.Bool("list", false, "Pokaż znalezione instalacje")
	apply := fs.Bool("apply", false, "Wykonaj operację po podglądzie")
	noninteractive := fs.Bool("non-interactive", false, "Bez interaktywnego menu")
	tsv := fs.String("tsv", "", "Własna tabela TSV")
	partial := fs.Bool("allow-partial", false, "Pozwól na niepełne tłumaczenia (testy)")
	if err := fs.Parse(os.Args[2:]); err != nil {
		return 2
	}
	if len(fs.Args()) > 0 {
		fmt.Fprintln(os.Stderr, "BŁĄD: nieznany argument:", fs.Args())
		return 2
	}
	if action == "uninstall" && (*tsv != "" || *partial) {
		fmt.Fprintln(os.Stderr, "BŁĄD: opcje --tsv i --allow-partial dotyczą wyłącznie instalacji")
		return 2
	}
	paths := steam.Discover()
	if *list {
		if len(paths) == 0 {
			fmt.Fprintln(os.Stderr, "Nie znaleziono instalacji Steam Anvil Saga.")
			return 1
		}
		for _, p := range paths {
			fmt.Println(p)
		}
		return 0
	}
	stdinInfo, err := os.Stdin.Stat()
	interactive := err == nil && (stdinInfo.Mode()&os.ModeCharDevice) != 0 && !*noninteractive
	reader := bufio.NewReader(os.Stdin)
	chosen := *gameDir
	if chosen == "" {
		chosen = os.Getenv("ANVIL_SAGA_GAME_DIR")
	}
	var game string
	if chosen != "" {
		game = steam.CleanGameDir(chosen)
		if !steam.ValidGame(game) {
			fmt.Fprintln(os.Stderr, "BŁĄD: nie znaleziono Anvil Saga_Data/resources.assets w:", game)
			return 2
		}
	} else {
		game, err = steam.Choose(paths, interactive, reader)
		if err != nil {
			fmt.Fprintln(os.Stderr, "BŁĄD:", err)
			return 2
		}
	}
	fmt.Println("Katalog gry:", game)
	fmt.Println("Sprawdzam zasób i możliwość wykonania operacji (bez zapisu)...")
	if action == "install" {
		location := *tsv
		if location == "" {
			exe, e := os.Executable()
			if e != nil {
				fmt.Fprintln(os.Stderr, "BŁĄD:", e)
				return 2
			}
			// Release layout: wrappers in root and binary in bin/ .
			project := filepath.Dir(filepath.Dir(exe))
			location = filepath.Join(project, "data", "translation_pl.tsv")
		}
		if !filepath.IsAbs(location) {
			location, _ = filepath.Abs(location)
		}
		result, e := patcher.Install(game, location, false, *partial)
		if e != nil {
			fmt.Fprintln(os.Stderr, "BŁĄD:", e)
			return 2
		}
		fmt.Printf("Dopasowano %d/%d wierszy; plik oryginalny SHA256 %s\n", result.Matched, result.Total, result.OriginalSHA)
	} else {
		if e := patcher.Uninstall(game, false); e != nil {
			fmt.Fprintln(os.Stderr, "BŁĄD:", e)
			return 2
		}
		fmt.Println("Podgląd: kopia oryginału jest poprawna, przywrócenie możliwe.")
	}
	confirmed := *apply
	if !confirmed && interactive {
		if action == "install" {
			fmt.Print("ZAINSTALOWAĆ spolszczenie? [t/N]: ")
		} else {
			fmt.Print("PRZYWRÓCIĆ oryginalną wersję? [t/N]: ")
		}
		answer, _ := reader.ReadString('\n')
		answer = strings.ToLower(strings.TrimSpace(answer))
		confirmed = answer == "t" || answer == "tak" || answer == "y" || answer == "yes"
	}
	if !confirmed {
		fmt.Println("TRYB PODGLĄDU: nie zapisano żadnych plików. Aby zatwierdzić, dodaj --apply.")
		return 0
	}
	fmt.Println("Wykonuję operację na wskazanym katalogu gry...")
	if action == "install" {
		location := *tsv
		if location == "" {
			exe, _ := os.Executable()
			location = filepath.Join(filepath.Dir(filepath.Dir(exe)), "data", "translation_pl.tsv")
		}
		result, e := patcher.Install(game, location, true, *partial)
		if e != nil {
			fmt.Fprintln(os.Stderr, "BŁĄD:", e)
			return 2
		}
		fmt.Printf("ZAINSTALOWANO (%d/%d). W grze wybierz drugi język (Русский).\n", result.Matched, result.Total)
	} else {
		if e := patcher.Uninstall(game, true); e != nil {
			fmt.Fprintln(os.Stderr, "BŁĄD:", e)
			return 2
		}
		fmt.Println("ODINSTALOWANO. Oryginalny resources.assets przywrócony.")
	}
	return 0
}

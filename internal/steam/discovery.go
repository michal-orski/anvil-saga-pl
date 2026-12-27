// Package steam finds installed Anvil Saga games without requiring Steam to be running.
package steam

import (
	"bufio"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
)

const appID = "1587540"
const relativeAsset = "Anvil Saga_Data/resources.assets"

var pairRe = regexp.MustCompile(`"([^"\\]+)"\s+"((?:\\.|[^"\\])*)"`)

func UnescapeVDF(s string) string {
	return strings.ReplaceAll(strings.ReplaceAll(s, `\\`, `\`), `\"`, `"`)
}
func Fields(path string) [][2]string {
	b, e := os.ReadFile(path)
	if e != nil {
		return nil
	}
	s := strings.TrimPrefix(string(b), "\ufeff")
	matches := pairRe.FindAllStringSubmatch(s, -1)
	out := make([][2]string, 0, len(matches))
	for _, m := range matches {
		out = append(out, [2]string{strings.ToLower(m[1]), UnescapeVDF(m[2])})
	}
	return out
}

func CleanGameDir(s string) string {
	s = strings.Trim(strings.TrimSpace(s), `"'`)
	if s == "" {
		return ""
	}
	if strings.HasPrefix(s, "~/") {
		if home, e := os.UserHomeDir(); e == nil {
			s = filepath.Join(home, s[2:])
		}
	}
	s = os.ExpandEnv(s)
	p, e := filepath.Abs(s)
	if e != nil {
		return ""
	}
	p = filepath.Clean(p)
	if strings.EqualFold(filepath.Base(p), "resources.assets") && strings.EqualFold(filepath.Base(filepath.Dir(p)), "Anvil Saga_Data") {
		p = filepath.Dir(filepath.Dir(p))
	}
	if strings.EqualFold(filepath.Base(p), "Anvil Saga_Data") {
		p = filepath.Dir(p)
	}
	return p
}
func ValidGame(game string) bool {
	if game == "" {
		return false
	}
	i, e := os.Stat(filepath.Join(game, filepath.FromSlash(relativeAsset)))
	return e == nil && i.Mode().IsRegular()
}
func unique(paths []string) []string {
	out := []string{}
	seen := map[string]bool{}
	for _, p := range paths {
		if p == "" {
			continue
		}
		p = CleanGameDir(p)
		if p == "" {
			continue
		}
		// Resolve existing symlinks, so Steam roots referenced through multiple links are not double-counted.
		if v, e := filepath.EvalSymlinks(p); e == nil {
			p = v
		}
		k := p
		if runtime.GOOS == "windows" {
			k = strings.ToLower(k)
		}
		if !seen[k] {
			out = append(out, p)
			seen[k] = true
		}
	}
	return out
}
func regSteamRoots() []string {
	if runtime.GOOS != "windows" {
		return nil
	}
	queries := [][2]string{
		{`HKCU\Software\Valve\Steam`, `SteamPath`},
		{`HKLM\SOFTWARE\Valve\Steam`, `InstallPath`},
		{`HKLM\SOFTWARE\WOW6432Node\Valve\Steam`, `InstallPath`},
	}
	roots := []string{}
	for _, q := range queries {
		data, err := exec.Command("reg", "query", q[0], "/v", q[1]).Output()
		if err != nil {
			continue
		}
		for _, l := range strings.Split(string(data), "\n") {
			if !strings.Contains(l, "REG_SZ") && !strings.Contains(l, "REG_EXPAND_SZ") {
				continue
			}
			for _, sep := range []string{"REG_EXPAND_SZ", "REG_SZ"} {
				if ix := strings.Index(l, sep); ix >= 0 {
					path := strings.TrimSpace(l[ix+len(sep):])
					if path != "" {
						roots = append(roots, path)
					}
					break
				}
			}
		}
	}
	return roots
}
func Roots() []string {
	for _, key := range []string{"STEAM_PATH", "STEAM_DIR", "STEAMROOT"} {
		if v := os.Getenv(key); v != "" {
			return unique([]string{v})
		}
	}
	var raw []string
	if runtime.GOOS == "windows" {
		raw = append(raw, regSteamRoots()...)
		for _, key := range []string{"PROGRAMFILES(X86)", "ProgramFiles(x86)", "PROGRAMFILES", "ProgramFiles"} {
			if v := os.Getenv(key); v != "" {
				raw = append(raw, filepath.Join(v, "Steam"))
			}
		}
		if v := os.Getenv("LOCALAPPDATA"); v != "" {
			raw = append(raw, filepath.Join(v, "Steam"))
		}
		if v := os.Getenv("SystemDrive"); v != "" {
			raw = append(raw, filepath.Join(v+`\`, "Program Files (x86)", "Steam"))
		}
	} else {
		home, _ := os.UserHomeDir()
		for _, p := range []string{
			".steam/debian-installation", ".steam/root", ".steam/steam", ".local/share/Steam",
			".var/app/com.valvesoftware.Steam/.local/share/Steam",
			".var/app/com.valvesoftware.Steam/.steam/steam",
			"snap/steam/common/.local/share/Steam", "snap/steam/common/.steam/root",
		} {
			raw = append(raw, filepath.Join(home, p))
		}
		if v := os.Getenv("XDG_DATA_HOME"); v != "" {
			raw = append(raw, filepath.Join(v, "Steam"))
		}
	}
	return unique(raw)
}
func Libraries(roots []string) []string {
	lib := append([]string(nil), roots...)
	for _, root := range roots {
		for _, p := range []string{filepath.Join(root, "steamapps", "libraryfolders.vdf"), filepath.Join(root, "config", "libraryfolders.vdf")} {
			for _, field := range Fields(p) {
				if field[0] == "path" && strings.TrimSpace(field[1]) != "" {
					lib = append(lib, field[1])
				}
			}
		}
	}
	return unique(lib)
}
func Discover() []string {
	found := []string{}
	// Explicit override wins during selection in main; discovery still lists all games.
	if v := os.Getenv("ANVIL_SAGA_GAME_DIR"); v != "" {
		p := CleanGameDir(v)
		if ValidGame(p) {
			found = append(found, p)
		}
	}
	for _, root := range Libraries(Roots()) {
		steamapps := filepath.Join(root, "steamapps")
		names := []string{}
		for _, entry := range Fields(filepath.Join(steamapps, "appmanifest_"+appID+".acf")) {
			if entry[0] == "installdir" {
				names = append(names, entry[1])
			}
		}
		names = append(names, "Anvil Saga")
		for _, name := range names {
			if name == "" || name == "." || name == ".." || strings.ContainsAny(name, `/\`) {
				continue
			}
			dir := filepath.Join(steamapps, "common", name)
			if ValidGame(dir) {
				found = append(found, dir)
			}
		}
	}
	return unique(found)
}

// Choose gives interactive users a numbered menu and a manual-path alternative.
func Choose(paths []string, interactive bool, reader *bufio.Reader) (string, error) {
	if len(paths) > 0 {
		fmt.Println("Znalezione instalacje Anvil Saga:")
		for i, p := range paths {
			fmt.Printf("  %d. %s\n", i+1, p)
		}
	} else {
		fmt.Println("Nie wykryto automatycznie instalacji Anvil Saga.")
	}
	if !interactive {
		if len(paths) == 1 {
			return paths[0], nil
		}
		if len(paths) > 1 {
			return "", fmt.Errorf("Wykryto kilka instalacji. Wskaż jedną przy pomocy --game-dir")
		}
		return "", fmt.Errorf("Podaj lokalizację gry przez --game-dir lub ANVIL_SAGA_GAME_DIR")
	}
	for {
		if len(paths) > 0 {
			fmt.Print("Wybierz numer, M — własna ścieżka, Q — anuluj [Enter = 1]: ")
		} else {
			fmt.Print("Wpisz ścieżkę gry lub M — własna ścieżka, Q — anuluj: ")
		}
		answer, err := reader.ReadString('\n')
		if err != nil && len(answer) == 0 {
			return "", fmt.Errorf("Anulowano wybór: %w", err)
		}
		answer = strings.TrimSpace(answer)
		if strings.EqualFold(answer, "q") {
			return "", fmt.Errorf("Anulowano")
		}
		var chosen string
		if strings.EqualFold(answer, "m") {
			fmt.Print("Katalog gry (z Anvil Saga_Data): ")
			custom, e := reader.ReadString('\n')
			if e != nil && custom == "" {
				return "", e
			}
			chosen = CleanGameDir(custom)
		} else if answer == "" && len(paths) > 0 {
			chosen = paths[0]
		} else if len(paths) == 0 {
			chosen = CleanGameDir(answer)
		} else {
			var number int
			if _, e := fmt.Sscanf(answer, "%d", &number); e == nil && number >= 1 && number <= len(paths) {
				chosen = paths[number-1]
			}
		}
		if !ValidGame(chosen) {
			fmt.Println("Nie znaleziono pliku Anvil Saga_Data/resources.assets we wskazanym katalogu. Spróbuj ponownie.")
			continue
		}
		return chosen, nil
	}
}

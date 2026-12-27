package steam

import (
	"bufio"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func prepareLibrary(t *testing.T, root, folder string) string {
	t.Helper()
	d := filepath.Join(root, "steamapps", "common", folder, "Anvil Saga_Data")
	if e := os.MkdirAll(d, 0755); e != nil {
		t.Fatal(e)
	}
	if e := os.WriteFile(filepath.Join(d, "resources.assets"), []byte("mock"), 0644); e != nil {
		t.Fatal(e)
	}
	return filepath.Dir(d)
}
func TestDiscoverSteamSecondLibraryAndManualPath(t *testing.T) {
	base := t.TempDir()
	root := filepath.Join(base, "steam root")
	other := filepath.Join(base, "second drive", "Steam library")
	os.MkdirAll(filepath.Join(root, "steamapps"), 0755)
	game := prepareLibrary(t, other, "Custom Anvil Saga")
	vdf := `"libraryfolders" { "0" { "path" "` + root + `" } "1" { "path" "` + other + `" } }`
	if e := os.WriteFile(filepath.Join(root, "steamapps", "libraryfolders.vdf"), []byte(vdf), 0644); e != nil {
		t.Fatal(e)
	}
	if e := os.WriteFile(filepath.Join(other, "steamapps", "appmanifest_1587540.acf"), []byte(`"AppState" { "installdir" "Custom Anvil Saga" }`), 0644); e != nil {
		t.Fatal(e)
	}
	t.Setenv("STEAM_PATH", root)
	t.Setenv("ANVIL_SAGA_GAME_DIR", "")
	found := Discover()
	if len(found) != 1 || found[0] != game {
		t.Fatalf("found: %#v; want %q", found, game)
	}
	if CleanGameDir(filepath.Join(game, "Anvil Saga_Data", "resources.assets")) != game {
		t.Fatal("asset path normalization failed")
	}
}
func TestExplicitSteamScopeIgnoresHome(t *testing.T) {
	base := t.TempDir()
	home := filepath.Join(base, "home")
	t.Setenv("HOME", home)
	real := prepareLibrary(t, filepath.Join(home, ".steam", "debian-installation"), "Anvil Saga")
	_ = real
	empty := filepath.Join(base, "isolated steam")
	os.MkdirAll(filepath.Join(empty, "steamapps"), 0755)
	t.Setenv("STEAM_PATH", empty)
	t.Setenv("STEAM_DIR", "")
	t.Setenv("STEAMROOT", "")
	t.Setenv("ANVIL_SAGA_GAME_DIR", "")
	if paths := Discover(); len(paths) != 0 {
		t.Fatalf("Steam override leak: %v", paths)
	}
}
func TestVDFEscaping(t *testing.T) {
	s := `C:\\Games\\SteamLibrary`
	if got := UnescapeVDF(s); got != `C:\Games\SteamLibrary` {
		t.Fatalf("unescape %q", got)
	}
}

func TestChooseManualPathAndMultipleNoninteractive(t *testing.T) {
	base := t.TempDir()
	first := prepareLibrary(t, filepath.Join(base, "Steam"), "Anvil Saga")
	second := prepareLibrary(t, filepath.Join(base, "Second library"), "Anvil Saga")
	if got, err := Choose([]string{first, second}, false, bufio.NewReader(strings.NewReader(""))); err == nil || got != "" {
		t.Fatalf("must refuse ambiguous noninteractive choice: %q, %v", got, err)
	}
	choice, err := Choose([]string{first}, true, bufio.NewReader(strings.NewReader("M\n"+second+"\n")))
	if err != nil || choice != second {
		t.Fatalf("manual choice: %q %v", choice, err)
	}
}

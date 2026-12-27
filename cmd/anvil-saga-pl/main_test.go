package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestListCommandOnlyDetectsAndDoesNotWrite(t *testing.T) {
	root := filepath.Join(t.TempDir(), "Steam Client")
	game := filepath.Join(root, "steamapps", "common", "Anvil Saga")
	asset := filepath.Join(game, "Anvil Saga_Data", "resources.assets")
	if err := os.MkdirAll(filepath.Dir(asset), 0755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(asset, []byte("synthetic-game"), 0644); err != nil {
		t.Fatal(err)
	}
	t.Setenv("STEAM_PATH", root)
	t.Setenv("STEAM_DIR", "")
	t.Setenv("STEAMROOT", "")
	t.Setenv("ANVIL_SAGA_GAME_DIR", "")
	old := os.Args
	os.Args = []string{"anvil-saga-pl", "install", "--list"}
	defer func() { os.Args = old }()
	if got := run(); got != 0 {
		t.Fatalf("list exit=%d", got)
	}
	content, _ := os.ReadFile(asset)
	if string(content) != "synthetic-game" {
		t.Fatal("list changed the game")
	}
}
func TestRejectsInvalidCustomLocation(t *testing.T) {
	t.Setenv("ANVIL_SAGA_GAME_DIR", "")
	old := os.Args
	os.Args = []string{"anvil-saga-pl", "install", "--game-dir", filepath.Join(t.TempDir(), "missing"), "--apply", "--non-interactive"}
	defer func() { os.Args = old }()
	if got := run(); got != 2 {
		t.Fatalf("invalid custom location exit=%d", got)
	}
}
func TestRejectsUninstallTranslationFlags(t *testing.T) {
	old := os.Args
	os.Args = []string{"anvil-saga-pl", "uninstall", "--allow-partial"}
	defer func() { os.Args = old }()
	if got := run(); got != 2 {
		t.Fatalf("uninstall with --allow-partial exit=%d", got)
	}
}

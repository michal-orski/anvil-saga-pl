package patcher

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
)

type State struct {
	Schema       int    `json:"schema"`
	OriginalSHA  string `json:"original_sha256"`
	InstalledSHA string `json:"installed_sha256"`
	Matched      int    `json:"matched"`
	Total        int    `json:"total"`
}

type Result struct {
	Matched, Total int
	OriginalSHA    string
}

func gameRunning() bool {
	if runtime.GOOS == "linux" {
		ds, err := os.ReadDir("/proc")
		if err != nil {
			return false
		}
		for _, d := range ds {
			name := d.Name()
			if name == "" || name[0] < '0' || name[0] > '9' {
				continue
			}
			data, err := os.ReadFile(filepath.Join("/proc", name, "comm"))
			if err != nil {
				continue
			}
			n := strings.ToLower(strings.TrimSpace(string(data)))
			if strings.HasPrefix(n, "anvil saga") || strings.HasPrefix(n, "anvilsaga") {
				return true
			}
		}
	} else if runtime.GOOS == "windows" {
		result, err := exec.Command("tasklist", "/FO", "CSV", "/NH").Output()
		if err == nil {
			rows := bytes.Split(bytes.ToLower(result), []byte("\n"))
			for _, r := range rows {
				if bytes.Contains(r, []byte(`"anvil saga.exe"`)) || bytes.Contains(r, []byte(`"anvilsaga.exe"`)) {
					return true
				}
			}
		}
	}
	return false
}

func isFile(p string) bool { s, e := os.Stat(p); return e == nil && s.Mode().IsRegular() }

func verifyState(statePath, backup, resource string) (*State, error) {
	blob, err := os.ReadFile(statePath)
	if err != nil {
		return nil, err
	}
	var s State
	if err := json.Unmarshal(blob, &s); err != nil {
		return nil, fmt.Errorf("Uszkodzone metadane instalacji: %w", err)
	}
	if s.Schema != 1 || len(s.OriginalSHA) != 64 || len(s.InstalledSHA) != 64 {
		return nil, errors.New("Nieobsługiwane metadane instalacji")
	}
	if !isFile(backup) {
		return nil, errors.New("Brak kopii oryginału, mimo istniejącego stanu instalacji")
	}
	h, err := SHAFile(backup)
	if err != nil {
		return nil, err
	}
	if h != s.OriginalSHA {
		return nil, errors.New("Kopia oryginału ma inny hash")
	}
	if !isFile(resource) {
		return nil, errors.New("Nie znaleziono pliku gry")
	}
	h, err = SHAFile(resource)
	if err != nil {
		return nil, err
	}
	if h != s.InstalledSHA {
		return nil, errors.New("Plik gry zmodyfikowano po instalacji: odmowa nadpisania")
	}
	return &s, nil
}

func writeTemp(dest string, data []byte, mode os.FileMode) (string, error) {
	f, err := os.CreateTemp(filepath.Dir(dest), ".anvil-saga-pl-*.tmp")
	if err != nil {
		return "", err
	}
	temp := f.Name()
	ok := false
	defer func() {
		if !ok {
			_ = os.Remove(temp)
		}
	}()
	if err = f.Chmod(mode.Perm()); err == nil {
		_, err = f.Write(data)
	}
	if err == nil {
		err = f.Sync()
	}
	closeErr := f.Close()
	if err == nil {
		err = closeErr
	}
	if err != nil {
		return "", err
	}
	ok = true
	return temp, nil
}
func atomicBytes(dest string, data []byte, mode os.FileMode) error {
	tmp, err := writeTemp(dest, data, mode)
	if err != nil {
		return err
	}
	defer os.Remove(tmp)
	return os.Rename(tmp, dest)
}
func exclusiveBackup(src, dest string) error {
	sf, e := os.Open(src)
	if e != nil {
		return e
	}
	defer sf.Close()
	st, e := sf.Stat()
	if e != nil {
		return e
	}
	out, e := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, st.Mode().Perm())
	if e != nil {
		return e
	}
	ok := false
	defer func() {
		_ = out.Close()
		if !ok {
			_ = os.Remove(dest)
		}
	}()
	_, e = io.Copy(out, sf)
	if e != nil {
		return e
	}
	if e = out.Sync(); e != nil {
		return e
	}
	if e = out.Close(); e != nil {
		return e
	}
	ok = true
	return nil
}

func Install(game, tsv string, apply, allowPartial bool) (Result, error) {
	var result Result
	if gameRunning() {
		return result, errors.New("Gra Anvil Saga jest uruchomiona. Zamknij ją przed zmianami")
	}
	resource := filepath.Join(game, filepath.FromSlash(ResourceRelative))
	backup := resource + BackupSuffix
	statePath := resource + StateSuffix
	if !isFile(resource) {
		return result, fmt.Errorf("Nie znaleziono pliku gry: %s", resource)
	}
	source := resource
	var oldState *State
	if isFile(statePath) {
		st, e := verifyState(statePath, backup, resource)
		if e != nil {
			return result, e
		}
		oldState = st
		source = backup
	} else {
		if isFile(backup) {
			return result, errors.New("Istnieje kopia oryginału bez pliku stanu — sprawdź ręcznie")
		}
		if isFile(resource + ".bak") {
			return result, errors.New("Znaleziono resources.assets.bak (możliwy inny mod) — instalacja wstrzymana")
		}
	}
	raw, err := os.ReadFile(source)
	if err != nil {
		return result, err
	}
	asset, err := Parse(raw)
	if err != nil {
		return result, err
	}
	translations, err := ReadTSV(tsv)
	if err != nil {
		return result, err
	}
	content, matched, total, err := Translate(asset, translations, allowPartial)
	if err != nil {
		return result, err
	}
	result = Result{Matched: matched, Total: total, OriginalSHA: SHA(raw)}
	if !apply {
		return result, nil
	}
	patched, err := asset.Rewrite(content)
	if err != nil {
		return result, err
	}
	st, err := os.Stat(resource)
	if err != nil {
		return result, err
	}
	tempPatch, err := writeTemp(resource, patched, st.Mode())
	if err != nil {
		return result, err
	}
	defer os.Remove(tempPatch)
	newState := State{Schema: 1, OriginalSHA: result.OriginalSHA, InstalledSHA: SHA(patched), Matched: matched, Total: total}
	blob, err := json.MarshalIndent(newState, "", "  ")
	if err != nil {
		return result, err
	}
	tempState, err := writeTemp(statePath, blob, 0600)
	if err != nil {
		return result, err
	}
	defer os.Remove(tempState)
	var priorInstalled []byte
	if oldState != nil {
		priorInstalled, err = os.ReadFile(resource)
		if err != nil {
			return result, err
		}
	}
	backupMade := false
	if oldState == nil {
		if err = exclusiveBackup(resource, backup); err != nil {
			return result, err
		}
		backupMade = true
		check, e := SHAFile(backup)
		if e != nil || check != result.OriginalSHA {
			return result, errors.New("Kopia oryginału nie przeszła weryfikacji")
		}
	}
	if err = os.Rename(tempPatch, resource); err != nil {
		if backupMade {
			_ = os.Remove(backup)
		}
		return result, fmt.Errorf("Błąd zapisu zasobu gry: %w", err)
	}
	if err = os.Rename(tempState, statePath); err != nil {
		// Restore the exact previous resource, not necessarily the pristine backup:
		// an upgrade may be replacing a previously installed localization.
		rollback := raw
		if oldState != nil {
			rollback = priorInstalled
		}
		rollbackErr := atomicBytes(resource, rollback, st.Mode())
		if rollbackErr == nil && backupMade {
			_ = os.Remove(backup)
		}
		if rollbackErr != nil {
			return result, fmt.Errorf("Błąd zapisu stanu: %v; awaryjne przywrócenie również nie powiodło się: %w", err, rollbackErr)
		}
		return result, fmt.Errorf("Błąd zapisu stanu (zasób przywrócony): %w", err)
	}
	return result, nil
}

func Uninstall(game string, apply bool) error {
	if gameRunning() {
		return errors.New("Gra Anvil Saga jest uruchomiona. Zamknij ją przed zmianami")
	}
	resource := filepath.Join(game, filepath.FromSlash(ResourceRelative))
	backup := resource + BackupSuffix
	statePath := resource + StateSuffix
	if !isFile(statePath) || !isFile(backup) {
		return errors.New("Brak stanu/kopii polskiego moda: niczego nie przywracam")
	}
	state, err := verifyState(statePath, backup, resource)
	if err != nil {
		return err
	}
	if !apply {
		return nil
	}
	raw, err := os.ReadFile(backup)
	if err != nil {
		return err
	}
	st, err := os.Stat(resource)
	if err != nil {
		return err
	}
	if err = atomicBytes(resource, raw, st.Mode()); err != nil {
		return err
	}
	h, err := SHAFile(resource)
	if err != nil || h != state.OriginalSHA {
		return errors.New("Nie udało się potwierdzić przywrócenia oryginału; kopia zachowana")
	}
	if err = os.Remove(statePath); err != nil {
		return fmt.Errorf("Oryginał przywrócono, ale nie można usunąć metadanych instalacji: %w", err)
	}
	if err = os.Remove(backup); err != nil {
		return fmt.Errorf("Oryginał przywrócono, ale kopia została zachowana: %w", err)
	}
	return nil
}

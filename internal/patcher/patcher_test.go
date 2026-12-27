package patcher

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/csv"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func synthetic(t *testing.T, dest string) (string, string) {
	t.Helper()
	os.MkdirAll(filepath.Dir(dest), 0755)
	var lines []string
	for i := 1; i <= 150; i++ {
		english := fmt.Sprintf("Blacksmith %d", i)
		if i == 2 {
			english = `Welcome {0} <b>smith</b> \n #apprentice`
		}
		if i == 3 {
			english = `"Forge_of_the_year"`
		}
		lines = append(lines, fmt.Sprintf("Key%03d_%s_Русский %d_Deutsch %d_French %d_Italian %d_Spanish %d", i, english, i, i, i, i, i))
	}
	locale := strings.Join(lines, "\n")
	textasset := func(name, content string) []byte {
		blob := make([]byte, 4)
		binary.LittleEndian.PutUint32(blob, uint32(len(name)))
		blob = append(blob, []byte(name)...)
		blob = append(blob, make([]byte, align(len(blob), 4)-len(blob))...)
		sz := make([]byte, 4)
		binary.LittleEndian.PutUint32(sz, uint32(len(content)))
		blob = append(blob, sz...)
		blob = append(blob, []byte(content)...)
		blob = append(blob, make([]byte, align(len(blob), 4)-len(blob))...)
		return blob
	}
	a := textasset("Locale", locale)
	b := textasset("Other", "Unchanged")
	bstart := align(len(a), 8)
	data := append(append(append([]byte(nil), a...), make([]byte, bstart-len(a))...), b...)
	md := make([]byte, 4096)
	pos := 20
	put := func(blob []byte) { copy(md[pos:], blob); pos += len(blob) }
	put([]byte("2020.3.8f1\x00"))
	put([]byte{13, 0, 0, 0})
	put([]byte{0})
	put([]byte{1, 0, 0, 0})
	cls := make([]byte, 23)
	binary.LittleEndian.PutUint32(cls, uint32(49))
	cls[4] = 0
	cls[5] = 0xff
	cls[6] = 0xff
	put(cls)
	put([]byte{2, 0, 0, 0})
	pos = align(pos, 4)
	putObject := func(path uint64, start, size uint32) {
		obj := make([]byte, 20)
		binary.LittleEndian.PutUint64(obj, path)
		binary.LittleEndian.PutUint32(obj[8:], start)
		binary.LittleEndian.PutUint32(obj[12:], size)
		put(obj)
		pos = align(pos, 4)
	}
	putObject(6596, 0, uint32(len(a)))
	putObject(9999, uint32(bstart), uint32(len(b)))
	binary.BigEndian.PutUint32(md[:4], uint32(4096))
	binary.BigEndian.PutUint32(md[4:8], uint32(4096+len(data)))
	binary.BigEndian.PutUint32(md[8:12], 20)
	binary.BigEndian.PutUint32(md[12:16], 4096)
	raw := append(md, data...)
	if e := os.WriteFile(dest, raw, 0644); e != nil {
		t.Fatal(e)
	}
	tsv := filepath.Join(filepath.Dir(filepath.Dir(dest)), "translations.tsv")
	f, e := os.Create(tsv)
	if e != nil {
		t.Fatal(e)
	}
	w := csv.NewWriter(f)
	w.Comma = '\t'
	_ = w.Write([]string{"line", "key_sha256", "pl"})
	for i := 1; i <= 150; i++ {
		text := fmt.Sprintf("Kowal %d", i)
		if i == 2 {
			text = `Witaj {0} <b>kowalu</b> \n #apprentice`
		}
		if i == 3 {
			text = "„Kuźnia_roku”"
		}
		_ = w.Write([]string{fmt.Sprint(i), SHA([]byte(fmt.Sprintf("Key%03d", i))), text})
	}
	w.Flush()
	if e := w.Error(); e != nil {
		t.Fatal(e)
	}
	_ = f.Close()
	return tsv, SHA(raw)
}
func TestInstallUninstallAndLegacyStateCompatibility(t *testing.T) {
	base := t.TempDir()
	game := filepath.Join(base, "Anvil Saga")
	resource := filepath.Join(game, filepath.FromSlash(ResourceRelative))
	tsv, originalHash := synthetic(t, resource)
	r, e := Install(game, tsv, false, false)
	if e != nil {
		t.Fatal(e)
	}
	if r.Matched != 150 || r.Total != 150 {
		t.Fatalf("unexpected result %+v", r)
	}
	h, _ := SHAFile(resource)
	if h != originalHash {
		t.Fatal("preview changed original")
	}
	_, e = Install(game, tsv, true, false)
	if e != nil {
		t.Fatal(e)
	}
	h, _ = SHAFile(resource)
	if h == originalHash {
		t.Fatal("install did not patch")
	}
	if _, e = Install(game, tsv, true, false); e != nil {
		t.Fatalf("reinstall error: %v", e)
	}
	if e = Uninstall(game, false); e != nil {
		t.Fatal(e)
	}
	if e = Uninstall(game, true); e != nil {
		t.Fatal(e)
	}
	h, _ = SHAFile(resource)
	if h != originalHash {
		t.Fatal("restore hash mismatch")
	}
	if isFile(resource+StateSuffix) || isFile(resource+BackupSuffix) {
		t.Fatal("leftover metadata")
	}
}
func TestRefusesExternalChanges(t *testing.T) {
	base := t.TempDir()
	game := filepath.Join(base, "Anvil Saga")
	resource := filepath.Join(game, filepath.FromSlash(ResourceRelative))
	tsv, _ := synthetic(t, resource)
	_, e := Install(game, tsv, true, false)
	if e != nil {
		t.Fatal(e)
	}
	f, e := os.OpenFile(resource, os.O_APPEND|os.O_WRONLY, 0)
	if e != nil {
		t.Fatal(e)
	}
	_, e = f.WriteString("OTHER MOD")
	_ = f.Close()
	if e != nil {
		t.Fatal(e)
	}
	if e = Uninstall(game, true); e == nil {
		t.Fatal("must not overwrite external changes")
	}
	if !isFile(resource + BackupSuffix) {
		t.Fatal("backup must survive conflict")
	}
}
func TestReadPublicTranslation(t *testing.T) {
	translations, e := ReadTSV(filepath.Join("..", "..", "data", "translation_pl.tsv"))
	if e != nil {
		t.Fatal(e)
	}
	if len(translations) != 9815 {
		t.Fatalf("%d rows", len(translations))
	}
}
func TestRejectsUnsupportedUnityAndBadPlaceholder(t *testing.T) {
	base := t.TempDir()
	game := filepath.Join(base, "Anvil Saga")
	resource := filepath.Join(game, filepath.FromSlash(ResourceRelative))
	tsv, _ := synthetic(t, resource)
	raw, _ := os.ReadFile(resource)
	binary.BigEndian.PutUint32(raw[8:12], 21)
	if _, e := Parse(raw); e == nil {
		t.Fatal("should reject version")
	}
	raw, _ = os.ReadFile(resource)
	asset, e := Parse(raw)
	if e != nil {
		t.Fatal(e)
	}
	m, e := ReadTSV(tsv)
	if e != nil {
		t.Fatal(e)
	}
	m[keyLine{2, SHA([]byte("Key002"))}] = `Witaj {1} <b>kowalu</b> \n #apprentice`
	if _, _, _, e = Translate(asset, m, true); e == nil {
		t.Fatal("placeholder mismatch accepted")
	}
}
func TestDuplicateKeyDoesNotCopyTranslation(t *testing.T) {
	base := t.TempDir()
	game := filepath.Join(base, "Anvil Saga")
	resource := filepath.Join(game, filepath.FromSlash(ResourceRelative))
	_, _ = synthetic(t, resource)
	raw, _ := os.ReadFile(resource)
	asset, e := Parse(raw)
	if e != nil {
		t.Fatal(e)
	}
	asset.Text = strings.Replace(asset.Text, "Key002_", "Key001_", 1)
	m := map[keyLine]string{{1, SHA([]byte("Key001"))}: "Kowal pierwszy"}
	result, matched, _, e := Translate(asset, m, true)
	if e != nil {
		t.Fatal(e)
	}
	if matched != 1 || !strings.Contains(result, "Key001_Welcome {0}") {
		t.Fatal("wrong fallback")
	}
}
func TestByteHashUtility(t *testing.T) {
	raw := []byte("abc")
	wanted := sha256.Sum256(raw)
	if SHA(raw) != fmt.Sprintf("%x", wanted) {
		t.Fatal("sha256 mismatch")
	}
}

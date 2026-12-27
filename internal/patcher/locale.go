// Package patcher edits one Unity SerializedFile v20 TextAsset named Locale.
// The proprietary game file is read from the user's installation, never bundled.
package patcher

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"sort"
	"strings"
	"unicode/utf8"
)

const ResourceRelative = "Anvil Saga_Data/resources.assets"
const BackupSuffix = ".anvil-saga-pl.original.bak"
const StateSuffix = ".anvil-saga-pl.state.json"

type assetObject struct {
	start, size uint32
	class       int32
	metaPos     int
}
type Locale struct {
	Raw        []byte
	Meta       []byte
	DataOffset int
	Target     assetObject
	Objects    []assetObject
	NamePrefix []byte
	Text       string
	OldSpan    int
	NextStart  int
}

func failIf(condition bool, format string, values ...any) error {
	if condition {
		return fmt.Errorf(format, values...)
	}
	return nil
}
func SHA(data []byte) string { d := sha256.Sum256(data); return hex.EncodeToString(d[:]) }
func SHAFile(path string) (string, error) {
	b, e := os.ReadFile(path)
	if e != nil {
		return "", e
	}
	return SHA(b), nil
}
func align(x, n int) int { return (x + n - 1) &^ (n - 1) }
func u32le(b []byte, off int) (uint32, error) {
	if off < 0 || off+4 > len(b) {
		return 0, errors.New("Uszkodzone metadane Unity (u32)")
	}
	return binary.LittleEndian.Uint32(b[off:]), nil
}
func i32le(b []byte, off int) (int32, error) { v, e := u32le(b, off); return int32(v), e }
func has(b []byte, start, size int) bool {
	return start >= 0 && size >= 0 && start <= len(b) && size <= len(b)-start
}

func Parse(raw []byte) (*Locale, error) {
	if len(raw) < 32 {
		return nil, errors.New("Plik Unity jest zbyt krótki")
	}
	declared := uint64(binary.BigEndian.Uint32(raw[4:8]))
	version := binary.BigEndian.Uint32(raw[8:12])
	dataOff := int(binary.BigEndian.Uint32(raw[12:16]))
	if version != 20 {
		return nil, fmt.Errorf("Nieobsługiwana wersja SerializedFile %d (wymagana 20)", version)
	}
	if raw[16] != 0 {
		return nil, errors.New("Nieobsługiwany format big-endian")
	}
	if declared != uint64(len(raw)) {
		return nil, errors.New("Długość pliku nie zgadza się z nagłówkiem Unity")
	}
	if !(20 < dataOff && dataOff < len(raw) && dataOff < 128*1024*1024) {
		return nil, errors.New("Błędny offset danych Unity")
	}
	meta := append([]byte(nil), raw[:dataOff]...)
	pos := 20
	end := bytes.IndexByte(meta[pos:], '\x00')
	if end < 0 || end > 255 {
		return nil, errors.New("Nie znaleziono nazwy wersji Unity")
	}
	pos += end + 1 + 4
	if !has(meta, pos, 5) {
		return nil, errors.New("Ucięta definicja typów")
	}
	tree := meta[pos] != 0
	pos++
	countRaw, _ := i32le(meta, pos)
	pos += 4
	if countRaw <= 0 || countRaw >= 100000 {
		return nil, errors.New("Błędna liczba typów")
	}
	classes := make([]int32, 0, countRaw)
	for i := int32(0); i < countRaw; i++ {
		if !has(meta, pos, 23) {
			return nil, errors.New("Ucięty typ Unity")
		}
		cls, _ := i32le(meta, pos)
		classes = append(classes, cls)
		pos += 7
		if cls == 114 {
			pos += 16
		}
		pos += 16
		if tree {
			if !has(meta, pos, 8) {
				return nil, errors.New("Ucięte drzewo typów")
			}
			nodes, _ := i32le(meta, pos)
			nbytes, _ := i32le(meta, pos+4)
			if nodes < 0 || nodes >= 1000000 || nbytes < 0 || nbytes >= 100000000 {
				return nil, errors.New("Błędny rozmiar drzewa typów")
			}
			pos += 8 + int(nodes)*24 + int(nbytes)
			if pos > len(meta) {
				return nil, errors.New("Drzewo typów wykracza poza metadane")
			}
		}
	}
	objCountRaw, err := i32le(meta, pos)
	if err != nil {
		return nil, err
	}
	pos += 4
	if objCountRaw <= 0 || objCountRaw >= 2000000 {
		return nil, errors.New("Błędna liczba obiektów")
	}
	objs := make([]assetObject, 0, int(objCountRaw))
	for i := int32(0); i < objCountRaw; i++ {
		pos = align(pos, 4)
		if !has(meta, pos, 20) {
			return nil, errors.New("Ucięta tablica obiektów")
		}
		start := binary.LittleEndian.Uint32(meta[pos+8:])
		size := binary.LittleEndian.Uint32(meta[pos+12:])
		idx := int32(binary.LittleEndian.Uint32(meta[pos+16:]))
		if idx < 0 || int(idx) >= len(classes) {
			return nil, errors.New("Błędny identyfikator typu obiektu")
		}
		if uint64(start)+uint64(size) > uint64(len(raw)-dataOff) {
			return nil, errors.New("Obiekt wykracza poza plik")
		}
		objs = append(objs, assetObject{start, size, classes[idx], pos})
		pos += 20
	}
	var target *assetObject
	for i := range objs {
		obj := objs[i]
		if obj.class != 49 || obj.size < 12 {
			continue
		}
		start := dataOff + int(obj.start)
		namelen := int(int32(binary.LittleEndian.Uint32(raw[start : start+4])))
		if namelen <= 0 || namelen > 256 || 4+namelen > int(obj.size) {
			continue
		}
		if string(raw[start+4:start+4+namelen]) == "Locale" {
			if target != nil {
				return nil, errors.New("Znaleziono więcej niż jeden zasób Locale")
			}
			target = &objs[i]
		}
	}
	if target == nil {
		return nil, errors.New("Nie znaleziono TextAsset Locale")
	}
	objectStart := dataOff + int(target.start)
	nameLen := int(int32(binary.LittleEndian.Uint32(raw[objectStart : objectStart+4])))
	prefixSize := align(4+nameLen, 4)
	if prefixSize+4 > int(target.size) {
		return nil, errors.New("Niepoprawny TextAsset Locale")
	}
	textSizeRaw := binary.LittleEndian.Uint32(raw[objectStart+prefixSize:])
	if textSizeRaw > uint32(int(target.size)-prefixSize-4) {
		return nil, errors.New("Uszkodzona długość Locale")
	}
	textBegin := objectStart + prefixSize + 4
	textBytes := raw[textBegin : textBegin+int(textSizeRaw)]
	if !utf8.Valid(textBytes) {
		return nil, errors.New("Locale nie jest UTF-8")
	}
	text := strings.TrimPrefix(string(textBytes), "\ufeff")
	starts := make([]int, 0)
	for _, obj := range objs {
		if obj.start > target.start {
			starts = append(starts, int(obj.start))
		}
	}
	if len(starts) == 0 {
		return nil, errors.New("Locale jest ostatnim obiektem: ten wariant nie jest obsługiwany")
	}
	sort.Ints(starts)
	next := starts[0]
	if int(target.start)+int(target.size) > next {
		return nil, errors.New("Nakładające się obiekty Unity")
	}
	span := next - int(target.start)
	if span%8 != 0 {
		return nil, errors.New("Niewłaściwe wyrównanie obiektów Unity")
	}
	for _, v := range raw[objectStart+int(target.size) : dataOff+next] {
		if v != 0 {
			return nil, errors.New("Niezerowe bajty wyrównania obiektu Locale")
		}
	}
	return &Locale{raw, meta, dataOff, *target, objs, append([]byte(nil), raw[objectStart:objectStart+prefixSize]...), text, span, next}, nil
}

func (l *Locale) Rewrite(content string) ([]byte, error) {
	body := append(append([]byte(nil), l.NamePrefix...), make([]byte, 4)...)
	binary.LittleEndian.PutUint32(body[len(l.NamePrefix):], uint32(len([]byte(content))))
	body = append(body, []byte(content)...)
	body = append(body, make([]byte, align(len(body), 4)-len(body))...)
	objSize := len(body)
	span := align(objSize, 8)
	delta := span - l.OldSpan
	total := int64(len(l.Raw)) + int64(delta)
	if total < 0 || total > 0xffffffff {
		return nil, errors.New("Nowy plik nie mieści się w formacie v20")
	}
	meta := append([]byte(nil), l.Meta...)
	binary.LittleEndian.PutUint32(meta[l.Target.metaPos+12:], uint32(objSize))
	for _, obj := range l.Objects {
		if obj.start > l.Target.start {
			next := int64(obj.start) + int64(delta)
			if next < 0 || next > 0xffffffff {
				return nil, errors.New("Offset obiektu nie mieści się w formacie")
			}
			binary.LittleEndian.PutUint32(meta[obj.metaPos+8:], uint32(next))
		}
	}
	binary.BigEndian.PutUint32(meta[4:], uint32(total))
	result := make([]byte, 0, int(total))
	result = append(result, meta...)
	result = append(result, l.Raw[l.DataOffset:l.DataOffset+int(l.Target.start)]...)
	result = append(result, body...)
	result = append(result, make([]byte, span-len(body))...)
	result = append(result, l.Raw[l.DataOffset+l.NextStart:]...)
	if int64(len(result)) != total {
		return nil, errors.New("Błędny rozmiar wynikowego zasobu")
	}
	check, e := Parse(result)
	if e != nil {
		return nil, fmt.Errorf("Weryfikacja nowego zasobu: %w", e)
	}
	if check.Text != content {
		return nil, errors.New("Weryfikacja tekstu Locale nie powiodła się")
	}
	return result, nil
}

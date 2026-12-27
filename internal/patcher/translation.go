package patcher

import (
	"encoding/csv"
	"errors"
	"fmt"
	"io"
	"os"
	"regexp"
	"strconv"
	"strings"
)

type keyLine struct {
	line int
	sha  string
}

var hashPattern = regexp.MustCompile(`^[0-9a-f]{64}$`)
var tokenPattern = regexp.MustCompile(`<[^<>]+>|\{[^{}]+\}|\\n|#[A-Za-z][A-Za-z0-9_]*`)

func splitLocale(line string) []string {
	cols := []string{}
	var b strings.Builder
	quoted := false
	for _, r := range line {
		if r == '"' {
			quoted = !quoted
		}
		if r == '_' && !quoted {
			cols = append(cols, b.String())
			b.Reset()
		} else {
			b.WriteRune(r)
		}
	}
	cols = append(cols, b.String())
	if quoted {
		return []string{line}
	}
	return cols
}

func ReadTSV(path string) (map[keyLine]string, error) {
	f, e := os.Open(path)
	if e != nil {
		return nil, e
	}
	defer f.Close()
	rd := csv.NewReader(f)
	rd.Comma = '\t'
	rd.FieldsPerRecord = -1
	header, e := rd.Read()
	if e != nil {
		return nil, e
	}
	if len(header) != 3 || strings.TrimPrefix(header[0], "\ufeff") != "line" || header[1] != "key_sha256" || header[2] != "pl" {
		return nil, errors.New("Nagłówek TSV musi zawierać line, key_sha256, pl")
	}
	out := make(map[keyLine]string)
	for {
		fields, e := rd.Read()
		if e == io.EOF {
			break
		}
		if e != nil {
			return nil, e
		}
		if len(fields) != 3 {
			return nil, errors.New("Błędna liczba kolumn TSV")
		}
		line, e := strconv.Atoi(fields[0])
		if e != nil {
			return nil, fmt.Errorf("Błędny numer wiersza %q", fields[0])
		}
		if !hashPattern.MatchString(fields[1]) {
			return nil, fmt.Errorf("Błędny hash w wierszu %d", line)
		}
		value := fields[2]
		if strings.ContainsAny(value, "\r\n\t\"") {
			return nil, fmt.Errorf("Nieobsługiwany znak w tłumaczeniu %d", line)
		}
		k := keyLine{line, fields[1]}
		if _, ok := out[k]; ok {
			return nil, fmt.Errorf("Duplikat wiersza %d", line)
		}
		out[k] = value
	}
	return out, nil
}

func tokenCount(s string) map[string]int {
	count := map[string]int{}
	for _, v := range tokenPattern.FindAllString(strings.Trim(s, "\""), -1) {
		count[v]++
	}
	return count
}
func checkTokens(en, pl string, idx int) error {
	a, b := tokenCount(en), tokenCount(pl)
	if len(a) != len(b) {
		return fmt.Errorf("Różne znaczniki w wierszu %d: EN=%v PL=%v", idx, a, b)
	}
	for key, n := range a {
		if b[key] != n {
			return fmt.Errorf("Różne znaczniki w wierszu %d: EN=%v PL=%v", idx, a, b)
		}
	}
	return nil
}

func Translate(l *Locale, t map[keyLine]string, allowPartial bool) (string, int, int, error) {
	lines := strings.Split(l.Text, "\n")
	sourceCounts := map[string]int{}
	for _, line := range lines {
		cols := splitLocale(line)
		if len(cols) == 7 {
			sourceCounts[SHA([]byte(cols[0]))]++
		}
	}
	byHash := map[string]map[string]bool{}
	for key, value := range t {
		if strings.TrimSpace(value) != "" {
			if byHash[key.sha] == nil {
				byHash[key.sha] = map[string]bool{}
			}
			byHash[key.sha][value] = true
		}
	}
	unique := map[string]string{}
	for sha, variants := range byHash {
		if sourceCounts[sha] == 1 && len(variants) == 1 {
			for v := range variants {
				unique[sha] = v
			}
		}
	}
	result := make([]string, 0, len(lines))
	matched, total := 0, 0
	for n, line := range lines {
		cols := splitLocale(line)
		if len(cols) != 7 {
			result = append(result, line)
			continue
		}
		total++
		sha := SHA([]byte(cols[0]))
		pl := t[keyLine{n + 1, sha}]
		if pl == "" {
			pl = unique[sha]
		}
		if strings.TrimSpace(pl) != "" {
			if e := checkTokens(cols[1], pl, n+1); e != nil {
				return "", 0, 0, e
			}
			if strings.Contains(pl, "_") {
				cols[2] = "\"" + pl + "\""
			} else {
				cols[2] = pl
			}
			matched++
		} else {
			cols[2] = cols[1]
		}
		result = append(result, strings.Join(cols, "_"))
	}
	if total <= 100 {
		return "", 0, 0, fmt.Errorf("Niepoprawny Locale: tylko %d rekordów", total)
	}
	if matched == 0 {
		return "", 0, 0, errors.New("Nie znaleziono dopasowanych tłumaczeń")
	}
	if !allowPartial && matched != total {
		return "", 0, 0, fmt.Errorf("Niepełne tłumaczenie: %d/%d", matched, total)
	}
	return strings.Join(result, "\n"), matched, total, nil
}

// Collect redistribution material from the actual linked Go modules.
// Uses only the Go standard library, and the builder's existing module cache.
package main

import (
	"crypto/sha256"
	"debug/buildinfo"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"runtime/debug"
	"sort"
	"strings"
)

type material struct {
	Path string `json:"path"`
	SHA256 string `json:"sha256"`
}

type module struct {
	Path string `json:"path"`
	Version string `json:"version"`
	Sum string `json:"sum"`
	EffectivePath string `json:"effective_path"`
	EffectiveVersion string `json:"effective_version"`
	EffectiveSum string `json:"effective_sum"`
	Files []material `json:"files"`
	HasLicense bool `json:"has_license_material"`
}

type inventory struct {
	GoVersion string `json:"go_version"`
	MainPath string `json:"main_path"`
	MainVersion string `json:"main_version"`
	Modules []module `json:"modules"`
	Toolchain []material `json:"toolchain_files"`
}

func must(err error) {
	if err != nil { panic(err) }
}

func command(args ...string) string {
	cmd := exec.Command("go", args...)
	cmd.Stderr = os.Stderr
	out, err := cmd.Output()
	must(err)
	return strings.TrimSpace(string(out))
}

// Go's module cache encodes uppercase ASCII as ! followed by lowercase.
func escape(s string) string {
	var b strings.Builder
	for _, r := range s {
		if r >= 'A' && r <= 'Z' { b.WriteRune('!'); b.WriteRune(r + 'a' - 'A') } else { b.WriteRune(r) }
	}
	return b.String()
}

func classify(rel string) (collect, license bool) {
	name := strings.ToUpper(filepath.Base(rel))
	parts := strings.FieldsFunc(name, func(r rune) bool { return r == '.' || r == '-' || r == '_' || r == ' ' })
	if len(parts) == 0 { return false, false }
	for _, p := range strings.Split(filepath.ToSlash(rel), "/") {
		if strings.EqualFold(p, "LICENSES") { return true, true }
	}
	switch parts[0] {
	case "LICENSE", "LICENCE", "COPYING", "UNLICENSE":
		return true, true
	case "NOTICE", "COPYRIGHT", "PATENTS", "AUTHORS", "ATTRIBUTION", "ACKNOWLEDGMENTS", "ACKNOWLEDGEMENTS", "LEGAL":
		return true, false
	}
	if strings.HasPrefix(name, "THIRD_PARTY") || strings.HasPrefix(name, "THIRD-PARTY") || strings.HasPrefix(name, "THIRDPARTY") { return true, false }
	return false, false
}

func collect(root, out, prefix string) ([]material, bool) {
	files := []material{}
	hasLicense := false
	must(filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil { return err }
		if d.IsDir() { return nil }
		rel, err := filepath.Rel(root, path)
		if err != nil { return err }
		wanted, isLicense := classify(rel)
		if !wanted || !d.Type().IsRegular() { return nil }
		data, err := os.ReadFile(path)
		if err != nil { return err }
		if len(data) == 0 { return nil }
		dest := filepath.Join(prefix, rel)
		full := filepath.Join(out, dest)
		if err := os.MkdirAll(filepath.Dir(full), 0755); err != nil { return err }
		if err := os.WriteFile(full, data, 0644); err != nil { return err }
		sum := sha256.Sum256(data)
		files = append(files, material{filepath.ToSlash(dest), hex.EncodeToString(sum[:])})
		// Nested license files are retained, but only module-root license material
		// (or a root LICENSES directory) satisfies the automatic coverage check.
		if isLicense && (filepath.Dir(rel) == "." || strings.HasPrefix(strings.ToUpper(filepath.ToSlash(rel)), "LICENSES/")) {
			hasLicense = true
		}
		return nil
	}))
	return files, hasLicense
}

func effective(m *debug.Module) *debug.Module {
	if m.Replace != nil { return m.Replace }
	return m
}

func main() {
	if len(os.Args) != 3 { panic("usage: collect-licenses BINARY OUTPUT") }
	info, err := buildinfo.ReadFile(os.Args[1])
	must(err)
	out := os.Args[2]
	must(os.MkdirAll(out, 0755))
	if info.GoVersion != runtime.Version() { panic("collector toolchain differs from compiled binary") }
	cache := command("env", "GOMODCACHE")
	mods := append([]*debug.Module{}, info.Deps...)
	if info.Main.Version != "" && info.Main.Version != "(devel)" {
		mods = append(mods, &info.Main)
	}
	sort.Slice(mods, func(i,j int) bool { return mods[i].Path < mods[j].Path })
	inv := inventory{GoVersion:info.GoVersion, MainPath:info.Main.Path, MainVersion:info.Main.Version, Modules:[]module{}}
	for i, m := range mods {
		e := effective(m)
		if !filepath.IsLocal(e.Path) || !strings.HasPrefix(e.Version, "v") || strings.ContainsAny(e.Version, "/\\") {
			panic("unsupported local or unversioned replacement: " + e.Path + "@" + e.Version)
		}
		root := filepath.Join(cache, escape(e.Path)+"@"+escape(e.Version))
		files, hasLicense := collect(root, out, fmt.Sprintf("modules/%04d", i+1))
		inv.Modules = append(inv.Modules, module{m.Path,m.Version,m.Sum,e.Path,e.Version,e.Sum,files,hasLicense})
		if !hasLicense { fmt.Fprintf(os.Stderr, "LICENSE REVIEW REQUIRED: %s@%s\n", e.Path,e.Version) }
	}
	// Collect Go's own root licensing material and notices within the standard
	// library source tree; do not copy the toolchain itself.
	for _, name := range []string{"LICENSE", "PATENTS"} {
		data, err := os.ReadFile(filepath.Join(runtime.GOROOT(), name))
		must(err)
		path := filepath.Join("toolchain", name)
		must(os.MkdirAll(filepath.Join(out, "toolchain"), 0755))
		must(os.WriteFile(filepath.Join(out,path),data,0644))
		sum := sha256.Sum256(data)
		inv.Toolchain = append(inv.Toolchain, material{path,hex.EncodeToString(sum[:])})
	}
	more, _ := collect(filepath.Join(runtime.GOROOT(),"src"),out,"toolchain/src")
	inv.Toolchain = append(inv.Toolchain,more...)
	data, err := json.MarshalIndent(inv,"","  ")
	must(err)
	must(os.WriteFile(filepath.Join(out,"go-inventory.json"),append(data,'\n'),0644))
}

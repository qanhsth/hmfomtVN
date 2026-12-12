// vitext - puts the VI> translations of text/**/*.txt into the built ROM (dialogue RIFF files).
//
//   vitext [--selftest] [--text DIR] [--charmap FILE] [--width N] IN.gba OUT.gba
//
// Dialogue lives in RIFF files: 'RIFF' size, 'SCR ' script chunk, 'STR ' text chunk.
//   STR chunk = 'STR ' size count  count*u32 offsets (from the end of the table)  00-terminated strings.
// Only the STR chunk is rebuilt.  If the new RIFF fits where the old one was it is written in place, otherwise it is
// appended after the end of the ROM (the ROM grows to the next power of two) and every pointer to it is patched.
// Strings whose VI> is empty keep their English text.  Plain C++17, no libraries.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "nfc_table.h"

namespace fs = std::filesystem;
typedef std::vector<uint8_t> Bytes;

static uint32_t rd32(const Bytes &d, size_t o) { return d[o] | d[o + 1] << 8 | d[o + 2] << 16 | (uint32_t)d[o + 3] << 24; }
static void wr32(Bytes &d, size_t o, uint32_t v) { for (int i = 0; i < 4; i++) d[o + i] = v >> (8 * i); }
[[noreturn]] static void die(const std::string &m) { fprintf(stderr, "vitext: %s\n", m.c_str()); exit(1); }

static Bytes read_file(const std::string &p)
{
    std::ifstream f(p, std::ios::binary);
    if (!f) die("cannot open " + p);
    return Bytes((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}

// ---------- UTF-8 ----------
static std::vector<uint32_t> utf8_decode(const std::string &s)
{
    std::vector<uint32_t> out;
    for (size_t i = 0; i < s.size();) {
        unsigned char c = s[i];
        int n = c < 0x80 ? 0 : c < 0xE0 ? 1 : c < 0xF0 ? 2 : 3;
        uint32_t cp = n == 0 ? c : c & (0x3F >> n);
        for (int k = 1; k <= n && i + k < s.size(); k++) cp = cp << 6 | (s[i + k] & 0x3F);
        out.push_back(cp); i += n + 1;
    }
    // compose: letter + combining mark -> precomposed letter (repeat, so A + ^ + ' works)
    std::vector<uint32_t> res;
    for (uint32_t cp : out) {
        if (!res.empty() && ((cp >= 0x300 && cp <= 0x36F) || cp == 0x31B)) {
            bool done = false;
            for (auto &r : kNfc) if (r[0] == res.back() && r[1] == cp) { res.back() = r[2]; done = true; break; }
            if (done) continue;
        }
        res.push_back(cp);
    }
    return res;
}
static std::string utf8_encode(uint32_t cp)
{
    std::string s;
    if (cp < 0x80) s += (char)cp;
    else if (cp < 0x800) { s += (char)(0xC0 | cp >> 6); s += (char)(0x80 | (cp & 0x3F)); }
    else if (cp < 0x10000) { s += (char)(0xE0 | cp >> 12); s += (char)(0x80 | (cp >> 6 & 0x3F)); s += (char)(0x80 | (cp & 0x3F)); }
    else { s += (char)(0xF0 | cp >> 18); s += (char)(0x80 | (cp >> 12 & 0x3F)); s += (char)(0x80 | (cp >> 6 & 0x3F)); s += (char)(0x80 | (cp & 0x3F)); }
    return s;
}

// ---------- charmap: reads the "codes" object of vi_wide_charmap.json:  "ạ": "83" ----------
static std::unordered_map<uint32_t, uint8_t> load_charmap(const std::string &path)
{
    std::unordered_map<uint32_t, uint8_t> m;
    Bytes raw = read_file(path);
    std::string t(raw.begin(), raw.end());
    size_t p = t.find("\"codes\"");
    if (p == std::string::npos) die(path + ": no \"codes\" object");
    p = t.find('{', p);
    if (p == std::string::npos) die(path + ": bad JSON");
    for (++p; p < t.size();) {
        size_t a = t.find('"', p), end = t.find('}', p);
        if (a == std::string::npos || (end != std::string::npos && end < a)) break;
        size_t b = t.find('"', a + 1);
        std::string key = t.substr(a + 1, b - a - 1);
        size_t c = t.find('"', b + 1), e = t.find('"', c + 1);
        std::string val = t.substr(c + 1, e - c - 1);
        std::string un;                        // JSON \uXXXX escapes (if the file was written with ensure_ascii)
        for (size_t k = 0; k < key.size(); k++) {
            if (key[k] == '\\' && k + 5 < key.size() + 0 && key[k + 1] == 'u') { un += utf8_encode(strtoul(key.substr(k + 2, 4).c_str(), nullptr, 16)); k += 5; }
            else un += key[k];
        }
        auto cps = utf8_decode(un);
        if (cps.size() == 1) m[cps[0]] = (uint8_t)strtoul(val.c_str(), nullptr, 16);
        p = e + 1;
    }
    if (m.empty()) die(path + ": no letters in \"codes\"");
    return m;
}

// ---------- text blocks ----------
struct Block { int id; uint32_t off; std::vector<std::string> vi; std::string file; };

static bool nonblank(const std::string &s) { return s.find_first_not_of(" \t\r") != std::string::npos; }

static std::map<uint32_t, Block> load_blocks(const std::string &root, int &nfiles)
{
    std::vector<std::string> files;
    if (fs::exists(root))
        for (auto &e : fs::recursive_directory_iterator(root))
            if (e.is_regular_file() && e.path().extension() == ".txt") files.push_back(e.path().string());
    std::sort(files.begin(), files.end());
    nfiles = files.size();
    std::map<uint32_t, std::vector<Block>> all;
    for (auto &f : files) {
        std::ifstream in(f);
        std::string ln;
        Block *cur = nullptr;
        std::vector<Block> local;
        while (std::getline(in, ln)) {
            if (!ln.empty() && ln.back() == '\r') ln.pop_back();
            if (ln.compare(0, 4, "### ") == 0) {
                unsigned id = 0, off = 0;
                size_t at = ln.find("@0x");
                if (at != std::string::npos && sscanf(ln.c_str() + 4, "%u", &id) == 1 && sscanf(ln.c_str() + at + 3, "%x", &off) == 1) {
                    local.push_back({(int)id, off, {}, f}); cur = &local.back();
                } else cur = nullptr;
            } else if (cur && ln.compare(0, 3, "VI>") == 0) {
                std::string t = ln.substr(3);
                if (!t.empty() && t[0] == ' ') t.erase(0, 1);
                cur->vi.push_back(t);
            }
            // note: push_back may move earlier blocks, so cur is refreshed below
            if (cur && !local.empty()) cur = &local.back();
        }
        for (auto &b : local) all[b.off].push_back(b);
    }
    std::map<uint32_t, Block> res;
    for (auto &kv : all) {
        std::vector<Block *> full;
        for (auto &b : kv.second) {
            bool any = false;
            for (auto &l : b.vi) any = any || nonblank(l);
            if (any) full.push_back(&b);
        }
        if (full.size() > 1 && full[0]->vi != full.back()->vi)
            fprintf(stderr, "warning: @0x%X translated in %zu files, using %s\n", kv.first, full.size(), full.back()->file.c_str());
        if (!full.empty()) res[kv.first] = *full.back();
    }
    return res;
}

// ---------- encoder ----------
struct Enc {
    std::unordered_map<uint32_t, uint8_t> map;
    int width = 0;
    // returns bytes; bad = characters without a glyph; wmax = widest line
    Bytes encode(const std::string &text, std::set<std::string> &bad, int &wmax) const
    {
        Bytes out;
        wmax = 0;
        int cur = 0;
        auto put = [&](std::initializer_list<int> b, int w) { for (int x : b) out.push_back(x); cur += w; wmax = std::max(wmax, cur); };
        auto cps = utf8_decode(text);
        for (size_t i = 0; i < cps.size(); i++) {
            uint32_t c = cps[i];
            if (c == '{') {
                if (i + 1 < cps.size() && cps[i + 1] == '{') { put({'{'}, 1); i++; continue; }
                size_t j = i + 1;
                std::string tag;
                while (j < cps.size() && cps[j] != '}' && cps[j] < 128) tag += (char)cps[j++];
                if (j < cps.size() && cps[j] == '}') {
                    if (tag == "wait") out.push_back(0x05);
                    else if (tag == "page") out.push_back(0x0C);
                    else if (tag == "tab") out.push_back(0x09);
                    else if (tag == "name") { out.push_back(0xFF); cur += 6; }
                    else {
                        unsigned a, b; char extra;
                        int n = sscanf(tag.c_str(), "%2x %2x%c", &a, &b, &extra);
                        if (tag.size() == 2 && sscanf(tag.c_str(), "%2x", &a) == 1) put({(int)a}, 1);
                        else if (tag.size() == 5 && tag[2] == ' ' && n == 2) put({(int)a, (int)b}, 2);
                        else bad.insert("{" + tag + "}");
                    }
                    i = j; continue;
                }
                bad.insert("{");
                continue;
            }
            if (c == '}') { if (i + 1 < cps.size() && cps[i + 1] == '}') i++; put({'}'}, 1); continue; }
            if (c == '\n') { out.push_back(0x0D); out.push_back(0x0A); cur = 0; continue; }
            auto it = map.find(c);
            if (it != map.end()) put({it->second}, 1);
            else if (c == 0x2019) put({0x81, 0x66}, 2);
            else if (c == 0x2026) put({0x81, 0x63}, 2);
            else if (c == 0xB7) put({0x81, 0x45}, 2);
            else if (c >= 0x20 && c < 0x7F) put({(int)c}, 1);
            else bad.insert(utf8_encode(c));
        }
        return out;
    }
};

// ---------- ROM structure ----------
struct Riff { uint32_t r, S, q, sz, c, end, area; std::vector<uint32_t> ent; };

static std::vector<Riff> parse_riffs(const Bytes &d, size_t &nriff)
{
    std::vector<Riff> res;
    nriff = 0;
    for (size_t p = 0x2A0000; p + 12 <= d.size(); p += 4) {
        if (memcmp(&d[p], "RIFF", 4) || memcmp(&d[p + 8], "SCR ", 4)) continue;
        uint32_t S = rd32(d, p + 4);
        if (!S || S >= 0x20000) continue;
        nriff++;
        size_t q = 0;
        for (size_t x = p + 8; x < p + S + 16 && x + 12 <= d.size(); x += 4)
            if (!memcmp(&d[x], "STR ", 4)) { q = x; break; }
        if (!q) continue;
        uint32_t sz = rd32(d, q + 4), c = rd32(d, q + 8);
        if (sz < 4 + 4 * c || c > 4096 || q + 8 + sz > d.size()) continue;
        Riff r{(uint32_t)p, S, (uint32_t)q, sz, c, (uint32_t)(q + 8 + sz), (uint32_t)(q + 12 + 4 * c), {}};
        for (uint32_t i = 0; i < c; i++) r.ent.push_back(rd32(d, q + 12 + 4 * i));
        res.push_back(r);
    }
    return res;
}

static std::vector<std::pair<uint32_t, uint32_t>> segments(const Riff &i)
{
    std::set<uint32_t> cuts(i.ent.begin(), i.ent.end());
    cuts.insert(0);
    std::vector<uint32_t> v;
    for (uint32_t x : cuts) if (i.area + x < i.end) v.push_back(x);
    std::vector<std::pair<uint32_t, uint32_t>> res;
    for (size_t k = 0; k < v.size(); k++) res.push_back({v[k], k + 1 < v.size() ? v[k + 1] : i.end - i.area});
    return res;
}

// returns false if nothing was translated in this RIFF
static bool rebuild(const Bytes &d, const Riff &i, const std::map<uint32_t, Block> &trans, const Enc &enc,
                    std::vector<std::string> &errs, Bytes &outRiff, int &hits)
{
    Bytes area;
    std::map<uint32_t, uint32_t> newpos;
    hits = 0;
    for (auto &sg : segments(i)) {
        Bytes orig(d.begin() + i.area + sg.first, d.begin() + i.area + sg.second);
        newpos[sg.first] = area.size();
        auto t = trans.find(i.area + sg.first);
        if (t == trans.end()) { area.insert(area.end(), orig.begin(), orig.end()); continue; }
        const Block &b = t->second;
        std::string text;
        for (size_t k = 0; k < b.vi.size(); k++) text += (k ? "\n" : "") + b.vi[k];
        while (!text.empty() && (text.back() == '\n' || text.back() == ' ')) text.pop_back();   // trailing blank VI> lines
        std::set<std::string> bad;
        int wmax;
        Bytes data = enc.encode(text, bad, wmax);
        char head[64];
        snprintf(head, sizeof head, "id %04d @0x%X: ", b.id, b.off);
        if (!bad.empty()) {
            std::string l;
            for (auto &x : bad) l += x + " ";
            errs.push_back(std::string(head) + "no glyph for " + l + "(kept in English)");
            area.insert(area.end(), orig.begin(), orig.end());
            continue;
        }
        if (enc.width && wmax > enc.width)
            errs.push_back(std::string(head) + "line of " + std::to_string(wmax) + " > " + std::to_string(enc.width) + " (still inserted)");
        size_t z = std::find(orig.begin(), orig.end(), 0) - orig.begin();
        area.insert(area.end(), data.begin(), data.end());
        area.push_back(0);
        if (z < orig.size()) area.insert(area.end(), orig.begin() + z + 1, orig.end());
        hits++;
    }
    if (!hits) return false;
    int delta = (int)area.size() - (int)(i.end - i.area);
    Bytes o(d.begin() + i.r, d.begin() + i.q);
    wr32(o, 4, i.S + delta);
    for (const char *s = "STR "; *s; s++) o.push_back(*s);
    for (uint32_t v : {i.sz + delta, i.c}) for (int k = 0; k < 4; k++) o.push_back(v >> (8 * k));
    for (uint32_t e : i.ent) { uint32_t v = newpos.count(e) ? newpos[e] : 0; for (int k = 0; k < 4; k++) o.push_back(v >> (8 * k)); }
    o.insert(o.end(), area.begin(), area.end());
    while (o.size() % 4) o.push_back(0);
    outRiff = o;
    return true;
}

int main(int argc, char **argv)
{
    std::string textdir = "text", charmap = "data/font16/vi_wide_charmap.json", in, out;
    int width = 0;
    bool selftest = false;
    for (int k = 1; k < argc; k++) {
        std::string a = argv[k];
        if (a == "--selftest") selftest = true;
        else if (a == "--text" && k + 1 < argc) textdir = argv[++k];
        else if (a == "--charmap" && k + 1 < argc) charmap = argv[++k];
        else if (a == "--width" && k + 1 < argc) width = atoi(argv[++k]);
        else if (in.empty()) in = a;
        else if (out.empty()) out = a;
        else die("unexpected argument " + a);
    }
    if (in.empty() || (out.empty() && !selftest)) die("usage: vitext [--selftest] [--text DIR] [--charmap FILE] [--width N] IN.gba OUT.gba");
    Bytes d = read_file(in);
    size_t nriff;
    auto riffs = parse_riffs(d, nriff);
    std::unordered_set<uint32_t> want;
    for (auto &r : riffs) want.insert(0x08000000 + r.r);
    std::unordered_map<uint32_t, std::vector<size_t>> where;
    for (size_t o = 0; o + 4 <= d.size(); o += 4) {
        uint32_t v = rd32(d, o);
        if ((v >> 24) == 8 && want.count(v)) where[v - 0x08000000].push_back(o);
    }
    if (selftest) {
        size_t a = 0, none = 0, multi = 0;
        for (auto &r : riffs) { a += r.S == r.end - r.r; none += where[r.r].empty(); multi += where[r.r].size() > 1; }
        printf("RIFF files: %zu, with a STR chunk: %zu\nRIFF size = STR end - RIFF start: %zu\n", nriff, riffs.size(), a);
        printf("RIFFs with no pointer: %zu, with several: %zu\nROM size 0x%zX\n", none, multi, d.size());
        return 0;
    }
    int nfiles;
    auto trans = load_blocks(textdir, nfiles);
    printf("vitext: read %d text file(s) in %s/, %zu block(s) with a non-empty VI> line\n", nfiles, textdir.c_str(), trans.size());
    Enc enc;
    enc.map = load_charmap(charmap);
    enc.width = width;
    std::vector<std::string> errs;
    Bytes tail;
    size_t base = (d.size() + 3) & ~(size_t)3;
    std::vector<std::pair<size_t, uint32_t>> patches;
    int nin = 0, nout = 0, nskip = 0, ns = 0;
    for (auto &r : riffs) {
        Bytes data;
        int hits;
        if (!rebuild(d, r, trans, enc, errs, data, hits)) continue;
        size_t cap = ((r.end + 3) & ~3u) - r.r;
        if (data.size() <= cap) {
            std::copy(data.begin(), data.end(), d.begin() + r.r);
            std::fill(d.begin() + r.r + data.size(), d.begin() + r.r + cap, 0);
            nin++; ns += hits;
        } else if (!where[r.r].empty()) {
            uint32_t pos = base + tail.size();
            tail.insert(tail.end(), data.begin(), data.end());
            for (size_t w : where[r.r]) patches.push_back({w, 0x08000000 + pos});
            nout++; ns += hits;
        } else {
            nskip++;
            char b[96];
            snprintf(b, sizeof b, "RIFF @0x%X grows and nothing points to it: kept in English", r.r);
            errs.push_back(b);
        }
    }
    for (auto &p : patches) wr32(d, p.first, p.second);
    d.resize(base, 0xFF);
    d.insert(d.end(), tail.begin(), tail.end());
    size_t size = 1 << 23;
    while (size < d.size()) size <<= 1;
    d.resize(size, 0xFF);
    std::ofstream f(out, std::ios::binary);
    if (!f) die("cannot write " + out);
    f.write((const char *)d.data(), d.size());
    printf("vitext: strings translated: %d   RIFF in place: %d, moved to the end: %d (%zu pointers patched), skipped: %d\n",
           ns, nin, nout, patches.size(), nskip);
    if (trans.size() > (size_t)ns) printf("vitext: %zu translated block(s) are not dialogue (menus/UI) or were rejected; they are not inserted by this tool\n", trans.size() - ns);
    for (size_t k = 0; k < errs.size() && k < 40; k++) printf("  %s\n", errs[k].c_str());
    if (errs.size() > 40) printf("  ... %zu more\n", errs.size() - 40);
    printf("vitext: ROM size 0x%zX written to %s\n", d.size(), out.c_str());
    return 0;
}

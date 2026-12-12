//! SFZ text parsing: comments, `#define`, `#include`, headers and opcodes, with the
//! `<control>` / `<global>` / `<master>` / `<group>` / `<region>` inheritance sfizz uses.

use std::collections::HashMap;
use std::path::{Component, Path, PathBuf};

use crate::Error;

/// Opcodes in the order they were written; later writes win on lookup.
pub type Opcodes = Vec<(String, String)>;

/// One `<region>` with every inherited opcode already merged in, plus the `<control>`
/// settings that apply to it.
#[derive(Debug, Clone, Default)]
pub struct RawRegion {
    pub opcodes: HashMap<String, String>,
    pub default_path: String,
    pub note_offset: i32,
    pub octave_offset: i32,
}

#[derive(Debug, Clone, Copy, PartialEq)]
enum Header {
    Control,
    Global,
    Master,
    Group,
    Region,
    /// `<curve>`, `<effect>`, `<midi>` and unknown headers: parsed, then ignored.
    Other,
}

const MAX_INCLUDE_DEPTH: usize = 16;
const MAX_TEXT: usize = 64 * 1024 * 1024;

/// Reads `path` and every file it `#include`s, keeping includes inside the instrument folder.
pub fn read_expanded(path: &Path) -> Result<String, Error> {
    let root = path.parent().unwrap_or(Path::new(".")).to_path_buf();
    let mut defines = HashMap::new();
    let mut out = String::new();
    expand(path, &root, &mut defines, &mut out, 0)?;
    Ok(out)
}

/// Expands `#define` and `#include` in text that has no file behind it (includes are refused).
pub fn expand_text(text: &str) -> Result<String, Error> {
    let mut defines = HashMap::new();
    let mut out = String::new();
    expand_str(text, None, &mut defines, &mut out, 0)?;
    Ok(out)
}

fn expand(
    path: &Path,
    root: &Path,
    defines: &mut HashMap<String, String>,
    out: &mut String,
    depth: usize,
) -> Result<(), Error> {
    let bytes = std::fs::read(path).map_err(|e| Error::Io(path.display().to_string(), e.to_string()))?;
    let text = String::from_utf8_lossy(&bytes);
    expand_str(&text, Some(root), defines, out, depth)
}

/// Strips comments, applies `#define` substitutions in order, and splices `#include`s.
fn expand_str(
    text: &str,
    root: Option<&Path>,
    defines: &mut HashMap<String, String>,
    out: &mut String,
    depth: usize,
) -> Result<(), Error> {
    if depth > MAX_INCLUDE_DEPTH {
        return Err(Error::Parse("#include nested too deeply".into()));
    }
    let text = strip_comments(text);
    for line in text.lines() {
        let t = line.trim_start();
        if let Some(rest) = t.strip_prefix("#define") {
            let mut it = rest.split_whitespace();
            if let (Some(name), Some(value)) = (it.next(), it.next()) {
                if name.starts_with('$') {
                    defines.insert(name.to_string(), value.to_string());
                }
            }
            continue;
        }
        let line = substitute(line, defines);
        let t = line.trim_start();
        if let Some(rest) = t.strip_prefix("#include") {
            let name = rest.trim().trim_matches('"');
            let Some(root) = root else {
                return Err(Error::Parse("#include needs a file on disk".into()));
            };
            let inc = safe_join(root, name)?;
            expand(&inc, root, defines, out, depth + 1)?;
            out.push('\n');
            continue;
        }
        out.push_str(&line);
        out.push('\n');
        if out.len() > MAX_TEXT {
            return Err(Error::Parse("instrument text too large".into()));
        }
    }
    Ok(())
}

/// `$NAME` substitution, longest names first so `$VEL1` never eats `$VEL10`.
fn substitute(line: &str, defines: &HashMap<String, String>) -> String {
    if !line.contains('$') || defines.is_empty() {
        return line.to_string();
    }
    let mut names: Vec<&String> = defines.keys().collect();
    names.sort_by_key(|n| std::cmp::Reverse(n.len()));
    let mut s = line.to_string();
    for n in names {
        if s.contains(n.as_str()) {
            s = s.replace(n.as_str(), &defines[n]);
        }
    }
    s
}

fn strip_comments(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let b = text.as_bytes();
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'/' && i + 1 < b.len() && b[i + 1] == b'/' {
            while i < b.len() && b[i] != b'\n' {
                i += 1;
            }
        } else if b[i] == b'/' && i + 1 < b.len() && b[i + 1] == b'*' {
            i += 2;
            while i + 1 < b.len() && !(b[i] == b'*' && b[i + 1] == b'/') {
                if b[i] == b'\n' {
                    out.push('\n');
                }
                i += 1;
            }
            i += 2;
        } else {
            // Copy one UTF-8 character.
            let ch = text[i..].chars().next().unwrap_or(' ');
            out.push(ch);
            i += ch.len_utf8();
        }
    }
    out
}

/// Joins an instrument-relative path, refusing absolute paths and `..` escapes.
pub fn safe_join(root: &Path, rel: &str) -> Result<PathBuf, Error> {
    let rel = rel.replace('\\', "/");
    let p = Path::new(&rel);
    let mut out = root.to_path_buf();
    let mut depth = 0i32;
    for c in p.components() {
        match c {
            Component::Normal(x) => {
                out.push(x);
                depth += 1;
            }
            Component::CurDir => {}
            Component::ParentDir => {
                depth -= 1;
                if depth < 0 {
                    return Err(Error::Path(rel.clone()));
                }
                out.pop();
            }
            Component::RootDir | Component::Prefix(_) => return Err(Error::Path(rel.clone())),
        }
    }
    Ok(out)
}

/// Splits expanded text into headers and their opcodes, then flattens the hierarchy.
pub fn regions(text: &str) -> Result<Vec<RawRegion>, Error> {
    let mut control: HashMap<String, String> = HashMap::new();
    let mut global: HashMap<String, String> = HashMap::new();
    let mut master: HashMap<String, String> = HashMap::new();
    let mut group: HashMap<String, String> = HashMap::new();
    let mut out = Vec::new();

    let mut current = Header::Other;
    let mut region: Option<HashMap<String, String>> = None;

    let flush = |region: &mut Option<HashMap<String, String>>,
                 out: &mut Vec<RawRegion>,
                 control: &HashMap<String, String>,
                 global: &HashMap<String, String>,
                 master: &HashMap<String, String>,
                 group: &HashMap<String, String>| {
        if let Some(r) = region.take() {
            let mut merged = global.clone();
            merged.extend(master.iter().map(|(k, v)| (k.clone(), v.clone())));
            merged.extend(group.iter().map(|(k, v)| (k.clone(), v.clone())));
            merged.extend(r);
            out.push(RawRegion {
                opcodes: merged,
                default_path: control.get("default_path").cloned().unwrap_or_default(),
                note_offset: control.get("note_offset").and_then(|v| v.parse().ok()).unwrap_or(0),
                octave_offset: control.get("octave_offset").and_then(|v| v.parse().ok()).unwrap_or(0),
            });
        }
    };

    for token in tokens(text) {
        match token {
            Token::Header(h) => {
                flush(&mut region, &mut out, &control, &global, &master, &group);
                current = match h.as_str() {
                    "control" => {
                        control.clear();
                        Header::Control
                    }
                    "global" => {
                        global.clear();
                        master.clear();
                        group.clear();
                        Header::Global
                    }
                    "master" => {
                        master.clear();
                        group.clear();
                        Header::Master
                    }
                    "group" => {
                        group.clear();
                        Header::Group
                    }
                    "region" => {
                        region = Some(HashMap::new());
                        Header::Region
                    }
                    _ => Header::Other,
                };
            }
            Token::Opcode(k, v) => match current {
                Header::Control => {
                    control.insert(k, v);
                }
                Header::Global => {
                    global.insert(k, v);
                }
                Header::Master => {
                    master.insert(k, v);
                }
                Header::Group => {
                    group.insert(k, v);
                }
                Header::Region => {
                    if let Some(r) = region.as_mut() {
                        r.insert(k, v);
                    }
                }
                Header::Other => {}
            },
        }
    }
    flush(&mut region, &mut out, &control, &global, &master, &group);
    Ok(out)
}

enum Token {
    Header(String),
    Opcode(String, String),
}

/// Tokenises one expanded document. Opcode values run until the next `name=` or header, so
/// sample paths with spaces survive, as in sfizz.
fn tokens(text: &str) -> Vec<Token> {
    let mut out = Vec::new();
    for line in text.lines() {
        let mut rest = line.trim();
        while !rest.is_empty() {
            if rest.starts_with('<') {
                if let Some(end) = rest.find('>') {
                    out.push(Token::Header(rest[1..end].trim().to_ascii_lowercase()));
                    rest = rest[end + 1..].trim_start();
                    continue;
                }
                break;
            }
            let Some(eq) = rest.find('=') else { break };
            let key = rest[..eq].trim();
            if key.is_empty() || key.contains(char::is_whitespace) {
                // Stray text: skip to the next word.
                match rest.find(char::is_whitespace) {
                    Some(sp) => {
                        rest = rest[sp..].trim_start();
                        continue;
                    }
                    None => break,
                }
            }
            let after = &rest[eq + 1..];
            let end = next_opcode_start(after);
            let value = after[..end].trim().to_string();
            out.push(Token::Opcode(key.to_string(), value));
            rest = after[end..].trim_start();
        }
    }
    out
}

/// Byte index in `s` where the next `name=` or `<header>` starts, or `s.len()`.
fn next_opcode_start(s: &str) -> usize {
    let b = s.as_bytes();
    let mut i = 0;
    while i < b.len() {
        if b[i].is_ascii_whitespace() {
            let start = i;
            while i < b.len() && b[i].is_ascii_whitespace() {
                i += 1;
            }
            if i < b.len() && b[i] == b'<' {
                return start;
            }
            let word = i;
            while i < b.len() && (b[i].is_ascii_alphanumeric() || b[i] == b'_' || b[i] == b'$') {
                i += 1;
            }
            if i > word && i < b.len() && b[i] == b'=' {
                return start;
            }
        } else {
            i += 1;
        }
    }
    b.len()
}

/// SFZ note value: a MIDI number or a name like `c4`, `f#3`, `eb2` (c4 = 60).
pub fn note(v: &str) -> Option<i32> {
    let v = v.trim();
    if let Ok(n) = v.parse::<i32>() {
        return Some(n);
    }
    let lower = v.to_ascii_lowercase();
    let mut chars = lower.chars();
    let base = match chars.next()? {
        'c' => 0,
        'd' => 2,
        'e' => 4,
        'f' => 5,
        'g' => 7,
        'a' => 9,
        'b' => 11,
        _ => return None,
    };
    let rest: String = chars.collect();
    let (acc, oct) = if let Some(r) = rest.strip_prefix('#') {
        (1, r)
    } else if let Some(r) = rest.strip_prefix('b') {
        (-1, r)
    } else {
        (0, rest.as_str())
    };
    let octave: i32 = oct.parse().ok()?;
    Some((octave + 1) * 12 + base + acc)
}

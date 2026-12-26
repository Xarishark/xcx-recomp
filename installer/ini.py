"""xcx.ini: set the game language and keep everything else (keys and syntax as runtime/cfg.c reads them).

A new file starts from xcx.ini.example, whose lines are all commented defaults. The language goes into `lang`
(a Switch language code, runtime/ov_system.c): an active `lang = ...` line is rewritten in place, else the commented
`# lang = ...` line of the example is activated (every version of the example has one), else the line is added to
[game], created at the end if missing: the section `lang`'s row gives (runtime/cfg_rows/game.inc), so the Setup and the
game's own save put it in the same place. Other lines, comments and line order stay as they are.
"""
import codecs
import os
import re
from pathlib import Path

# runtime/ov_system.c: the codes XCX_LANG accepts.
LANGUAGES = ('ja', 'en-US', 'en-GB', 'fr', 'fr-CA', 'de', 'it', 'es', 'es-419', 'nl', 'pt', 'pt-BR', 'ru', 'ko',
             'zh-CN', 'zh-TW', 'zh-Hans', 'zh-Hant')
# The game stops before the title screen in Russian (runtime/ov_system.c playable, issue #58), and in Chinese under
# the old codes zh-CN and zh-TW (issue #172): the runtime plays a lang = ru as en-US and the old Chinese codes as
# zh-Hans and zh-Hant, and the setup offers and writes the codes the game starts in.
SAME_AS = {'ru': 'en-US', 'zh-CN': 'zh-Hans', 'zh-TW': 'zh-Hant'}
PLAYABLE = tuple(code for code in LANGUAGES if code not in SAME_AS)
# Their text falls back to the Switch shared fonts (runtime/ov_system.c), which the installer does not extract.
NEED_SHARED_FONTS = ('ko', 'zh-CN', 'zh-TW', 'zh-Hans', 'zh-Hant')

# The key this module sets and its row's section (runtime/cfg_rows/).
SECTIONS = {'lang': 'game'}

# Lines as cfg_load and line_section (runtime/cfg.c) read them: only \n ends a line, blanks are spaces and tabs (and a
# \r at the end), a key's case and one XCX_ prefix don't count, and there are no comments behind a value.
LINE = re.compile(r'[^\n]*\n|[^\n]+')
ACTIVE = {key: re.compile(rf'([ \t]*)(?:xcx_)?{key}([ \t\r]*=[ \t]*)(.*?)([ \t\r]*?)(\r?\n?)', re.IGNORECASE | re.ASCII)
          for key in SECTIONS}
COMMENTED = re.compile(r'[ \t]*[#;][ \t]*(?:xcx_)?lang[ \t]*=.*?(\r?\n?)', re.IGNORECASE | re.ASCII)
SECTION = re.compile(r'[ \t]*\[([^\]\n]*)\]')


def playable(lang):
    """lang, or the code the game starts in for one it cannot start in (SAME_AS)."""
    return SAME_AS.get(lang, lang)


def value_of(match):
    """The value of an ACTIVE match as the game takes it, without its quotes; '' leaves the setting unset."""
    value = match[3]
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] == '"' else value


def active_lines(lines, key):
    """[(index, section, match)] of the lines that set key, in the file's order; section is None above the first."""
    found, section = [], None
    for i, line in enumerate(lines):
        header = SECTION.match(line)
        if header:
            section = header[1].strip(' \t\r').lower()
            continue
        m = ACTIVE[key].fullmatch(line)
        if m:
            found.append((i, section, m))
    return found


def used_line(found):
    """The one of active_lines the game takes its value from: the last with a value, as an empty one changes nothing
    (runtime/cfg.c, add). The last line when all are empty."""
    return next((f for f in reversed(found) if value_of(f[2])), found[-1])


def set_language(text, lang):
    """text with `lang = <lang>`; see the module docstring."""
    lines = LINE.findall(text)
    eol = '\r\n' if '\r\n' in text else '\n'
    found = active_lines(lines, 'lang')
    if found:
        i, _, m = found[-1]
        lines[i] = f'{m[1]}lang{m[2]}{lang}{m[5]}'
        return ''.join(lines)
    for i, line in enumerate(lines):
        m = COMMENTED.fullmatch(line)
        if m:
            lines[i] = f'lang = {lang}{m[1]}'
            return ''.join(lines)
    if lines and not lines[-1].endswith('\n'):
        lines[-1] += eol
    for i, line in enumerate(lines):
        m = SECTION.match(line)
        if m and m[1].strip(' \t\r').lower() == SECTIONS['lang']:
            lines.insert(i + 1, f'lang = {lang}{eol}')
            return ''.join(lines)
    if lines and lines[-1].strip():
        lines.append(eol)
    lines += [f'[game]{eol}', f'lang = {lang}{eol}']
    return ''.join(lines)


def get_language(text):
    """The language the game takes from text; None when it sets none."""
    found = active_lines(LINE.findall(text.partition('\0')[0]), 'lang')
    return value_of(used_line(found)[2]) or None if found else None


def read(path):
    """The text of an xcx.ini without its BOM, the line ends as they are."""
    return Path(path).read_bytes().decode('utf-8-sig')


def write(dest, lang, example=None):
    """Write dest/xcx.ini with lang; an existing file keeps its other lines, and one with nothing to change is not
    written. Returns the path."""
    path = Path(dest) / 'xcx.ini'
    bom = b''
    if path.is_file():
        data = path.read_bytes()
        text = data.decode('utf-8-sig')
        bom = codecs.BOM_UTF8 if data.startswith(codecs.BOM_UTF8) else b''
    elif example and Path(example).is_file():
        text = Path(example).read_text(encoding='utf-8')
    else:
        text = ''
    new = text if get_language(text) == lang else set_language(text, lang)
    if path.is_file() and new == text:
        return path
    tmp = path.with_name('xcx.ini.tmp')
    tmp.write_bytes(bom + new.encode('utf-8'))
    os.replace(tmp, path)
    return path

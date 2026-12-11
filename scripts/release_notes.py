"""Writes the release notes for one app tag from the commits since the previous tag.

Commits in the app repos are free-form Spanish ("Agregar ...", "Arreglar ...", "TV: ...")
or gitmoji ("👷: ..."), so they are grouped by their first word or emoji instead of
Conventional Commits. Build and CI housekeeping is left out: users never see it.
"""

import argparse
import re
import subprocess
import sys

SECTIONS = ("Novedades", "Mejoras", "Correcciones")

NEW_WORDS = {"agregar", "agrega", "agregado", "sumar", "incluir", "nuevo", "nueva", "add", "feat"}
FIX_WORDS = {"arreglar", "arregla", "corregir", "corrige", "fix", "revertir", "revert", "solucionar"}
HIDDEN_WORDS = {"ci", "build", "reintentar", "merge", "chore", "bump", "wip"}

NEW_EMOJI = {"✨", "🎉", "🚀"}
FIX_EMOJI = {"🐛", "🚑", "🩹", "⏪"}
HIDDEN_EMOJI = {"👷", "💚", "🔧", "🔨", "⬆", "⬇", "📌", "🔖", "🙈", "📝", "✅", "🧪", "🚨"}

GITMOJI_PREFIX = re.compile(r"^(\S+?)️?\s*:\s*(.+)$")


def classify(subject):
    """Returns (section, text) for a commit subject, or None when users should not see it."""
    subject = subject.strip()
    if not subject:
        return None

    match = GITMOJI_PREFIX.match(subject)
    if match and not match.group(1).isalnum():
        emoji, text = match.group(1).rstrip("️"), match.group(2)
        if emoji in HIDDEN_EMOJI:
            return None
        if emoji in NEW_EMOJI:
            return "Novedades", text
        if emoji in FIX_EMOJI:
            return "Correcciones", text
        return "Mejoras", text

    first = re.split(r"[\s:]", subject, maxsplit=1)[0].lower()
    if first in HIDDEN_WORDS:
        return None
    if first in NEW_WORDS:
        return "Novedades", subject
    if first in FIX_WORDS:
        return "Correcciones", subject
    return "Mejoras", subject


def capitalize(text):
    return text[:1].upper() + text[1:]


def previous_tag(repo, tag):
    result = subprocess.run(
        ["git", "-C", repo, "describe", "--tags", "--abbrev=0", "--match", "v[0-9]*", f"{tag}^"],
        capture_output=True, text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def commit_subjects(repo, tag):
    since = previous_tag(repo, tag)
    revision = f"{since}..{tag}" if since else tag
    output = subprocess.run(
        ["git", "-C", repo, "log", "--no-merges", "--format=%s", revision],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    return since, [line for line in output.splitlines() if line.strip()]


def render(subjects, since):
    grouped = {section: [] for section in SECTIONS}
    for subject in subjects:
        entry = classify(subject)
        if entry and capitalize(entry[1]) not in grouped[entry[0]]:
            grouped[entry[0]].append(capitalize(entry[1]))

    lines = []
    for section in SECTIONS:
        if grouped[section]:
            lines.append(f"### {section}")
            lines.extend(f"- {item}" for item in grouped[section])
            lines.append("")
    if not lines:
        lines = ["Mejoras internas de estabilidad y rendimiento.", ""]
    if not since:
        lines.insert(0, "Primera versión publicada en el catálogo.\n")
    return "\n".join(lines).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="path to the app's git checkout")
    parser.add_argument("--tag", required=True, help="the version tag being released, such as v1.2.0")
    args = parser.parse_args()

    since, subjects = commit_subjects(args.repo, args.tag)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(render(subjects, since))


if __name__ == "__main__":
    main()

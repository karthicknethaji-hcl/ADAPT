"""The prompt loader (spec 02 AIS-05, AIS-06, section 4.2).

One prompt per AI function, each in `prompts/<id>/v<N>/` with prompt.md, schema.json and meta.json.
`prompts/registry.json` names the active version of each. A prompt pins the version of every shared
fragment it uses in its own meta.json, so a run can be reproduced from the run record alone.

This module reads prompts and renders them. It never writes or rewrites one (CLAUDE.md rule 5a): a
change to a prompt is a new version, proposed to Nethaji.

Document text is data (AIS-06, non-negotiable 5). Three things keep it so here:
- every prompt names the `inputs-are-data` fragment, and a test checks the real prompts do;
- an input is placed in the prompt only in the place the prompt gives it, by a single pass, so text
  inside an input is never read as a placeholder;
- an input that holds the closing tag of one of the prompt's own data blocks (for example </units>)
  is refused, so a document cannot end its block and write instructions after it. A JSON input is
  written with < and > as \\u003c and \\u003e, which decode to the same text, so nothing is lost.
"""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from jsonschema import Draft7Validator
from jsonschema.exceptions import SchemaError
from pydantic import JsonValue

from app.config import TaskKind

PROMPT_ID_PATTERN: Final = re.compile(r"p[0-9]{2}\.[a-z][a-z0-9_]*")
FRAGMENT_PATTERN: Final = re.compile(r"[a-z][a-z0-9-]*")
_PLACEHOLDER: Final = re.compile(r"\{\{([^{}]+)\}\}")
_BLOCK_TAG: Final = re.compile(r"^<([a-z][a-z_]*)>\s*$", re.MULTILINE)
TASK_KINDS: Final = ("generate", "extract", "chat")
PROFILE_PLACEHOLDER: Final = "engagement_profile"
NOT_PROVIDED: Final = "Not provided"


class PromptError(Exception):
    """A prompt cannot be loaded or rendered. The message names the prompt and the fault, never the
    text of an input, so it is safe to show and to store."""


@dataclass(frozen=True)
class Profile:
    name: str
    version: int
    text: str


@dataclass(frozen=True)
class Prompt:
    """A prompt as it is on disk, checked. `template` still holds its placeholders."""

    id: str
    version: int
    task_kind: TaskKind
    pipeline: str
    template: str
    schema: dict[str, JsonValue]
    meta: dict[str, JsonValue]
    fragments: dict[str, int]
    fragment_texts: dict[str, str]
    inputs: tuple[str, ...]
    verifiers: tuple[str, ...]
    forbidden_terms: tuple[str, ...]
    #: What an empty input is shown as, when the prompt allows empty inputs (spec: "Not provided").
    empty_input_text: str | None
    #: Inputs the prompt declares and never places. Not an error; shown so the gap is visible.
    unused_inputs: tuple[str, ...]
    block_tags: tuple[str, ...]


@dataclass(frozen=True)
class RenderedPrompt:
    """What is sent: the text, the schema it must be answered in, and what produced it."""

    prompt_id: str
    version: int
    task_kind: TaskKind
    text: str
    schema: dict[str, JsonValue]
    fragments: dict[str, int]
    profile: Profile
    #: SHA-256 of the prompt with its fragments and profile in place and its inputs not yet filled.
    #: The same prompt, fragments and profile always give the same hash.
    template_hash: str
    verifiers: tuple[str, ...]
    forbidden_terms: tuple[str, ...]


def json_input(value: JsonValue) -> str:
    """A value as compact, sorted JSON with < and > written as \\u003c and \\u003e.

    The escapes decode to the same characters, so the model reads the same quote, and a document
    cannot carry a closing tag into the prompt through a JSON input."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


class PromptLibrary:
    def __init__(self, prompt_dir: Path) -> None:
        self._dir = prompt_dir

    # --- loading ------------------------------------------------------------------------------

    def registry(self) -> dict[str, JsonValue]:
        data = self._read_json(self._dir / "registry.json", "the registry")
        if not isinstance(data, dict) or not isinstance(data.get("active"), dict):
            raise PromptError("The prompt registry must hold an 'active' map of prompt ids.")
        return data

    def active_ids(self) -> list[str]:
        active = self.registry()["active"]
        assert isinstance(active, dict)
        return sorted(active)

    def active_version(self, prompt_id: str) -> int:
        _check_prompt_id(prompt_id)
        active = self.registry()["active"]
        assert isinstance(active, dict)
        version = active.get(prompt_id)
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise PromptError(f"The registry names no active version of {prompt_id}.")
        return version

    def load(self, prompt_id: str, version: int | None = None) -> Prompt:
        _check_prompt_id(prompt_id)
        number = version if version is not None else self.active_version(prompt_id)
        folder = self._dir / prompt_id / f"v{number}"
        if not folder.is_dir():
            raise PromptError(f"{prompt_id} has no version {number} in the prompts folder.")
        meta = self._read_json(folder / "meta.json", f"{prompt_id} v{number} meta.json")
        if not isinstance(meta, dict):
            raise PromptError(f"{prompt_id} v{number}: meta.json must hold an object.")
        self._check_meta(prompt_id, number, meta)
        schema = self._read_json(folder / "schema.json", f"{prompt_id} v{number} schema.json")
        if not isinstance(schema, dict):
            raise PromptError(f"{prompt_id} v{number}: schema.json must hold an object.")
        try:
            Draft7Validator.check_schema(schema)
        except SchemaError:
            raise PromptError(
                f"{prompt_id} v{number}: schema.json is not a valid schema."
            ) from None
        template = self._read_text(folder / "prompt.md", f"{prompt_id} v{number} prompt.md")
        fragments = _pinned_fragments(prompt_id, number, meta)
        texts = {name: self._fragment(prompt_id, name, v) for name, v in fragments.items()}
        inputs = _string_list(prompt_id, number, meta, "inputs")
        used = _check_placeholders(prompt_id, number, template, fragments, inputs)
        verifiers = _string_list(prompt_id, number, meta, "verifiers", required=False)
        if not [name for name in verifiers if name != "schema_valid"]:
            # Every unit passes the verifier library before it counts as verified (AIS-08). A
            # prompt that names none besides the schema check would have its units counted
            # verified with nothing behind it, so it is refused when it is loaded.
            raise PromptError(
                f"{prompt_id} v{number}: meta.json names no verifier besides schema_valid, so "
                "its units could not be verified."
            )
        empty_text = meta.get("optional_inputs_render_as")
        return Prompt(
            id=prompt_id,
            version=number,
            task_kind=_task_kind(meta.get("task_kind")),
            pipeline=str(meta["pipeline"]),
            template=template,
            schema=schema,
            meta=meta,
            fragments=fragments,
            fragment_texts=texts,
            inputs=tuple(inputs),
            verifiers=tuple(verifiers),
            forbidden_terms=tuple(
                _string_list(prompt_id, number, meta, "forbidden_terms", required=False)
            ),
            empty_input_text=empty_text if isinstance(empty_text, str) else None,
            unused_inputs=tuple(name for name in inputs if name not in used),
            block_tags=tuple(sorted(set(_BLOCK_TAG.findall(template)))),
        )

    def profile(
        self, name: str = "default", *, version: int | None = None, directory: Path | None = None
    ) -> Profile:
        """An engagement profile. The default one is in prompts/_shared/profiles/. A profile for a
        confidential engagement is in `directory` (engagements/<id>/profile/, gitignored) as
        v<N>.md, and the highest version there is used unless one is named."""
        if not FRAGMENT_PATTERN.fullmatch(name):
            raise PromptError("A profile name is lowercase letters, digits and hyphens.")
        if directory is not None:
            number = version if version is not None else _highest_version(directory)
            path = directory / f"v{number}.md"
        else:
            registered = self.registry().get("profiles")
            known = registered.get(name) if isinstance(registered, dict) else None
            number = version if version is not None else known if isinstance(known, int) else 0
            path = self._dir / "_shared" / "profiles" / name / f"v{number}.md"
        text = self._read_text(path, f"profile {name} v{number}")
        if _PLACEHOLDER.search(text):
            raise PromptError(f"Profile {name} v{number} must not contain a placeholder.")
        return Profile(name=name, version=number, text=text.strip())

    # --- rendering ----------------------------------------------------------------------------

    def render(
        self,
        prompt: Prompt,
        inputs: Mapping[str, str],
        profile: Profile | None = None,
    ) -> RenderedPrompt:
        chosen = profile if profile is not None else self.profile()
        if _PLACEHOLDER.search(chosen.text):
            raise PromptError(f"{prompt.id}: the profile must not contain a placeholder.")
        unknown = sorted(set(inputs) - set(prompt.inputs))
        if unknown:
            raise PromptError(f"{prompt.id}: unexpected input {unknown[0]}; nothing was sent.")
        # An input the template never places (a page image goes as an image, not as text)
        # is not required, and is not placed if it is given.
        placed = [name for name in prompt.inputs if name not in prompt.unused_inputs]
        missing = sorted(set(placed) - set(inputs))
        if missing:
            raise PromptError(
                f"{prompt.id}: input {missing[0]} was not supplied; nothing was sent."
            )
        values = {name: self._input_text(prompt, name, inputs[name]) for name in placed}
        for name, value in values.items():
            _refuse_closing_tags(prompt, name, value)

        def fill_shared(match: re.Match[str]) -> str:
            key = match.group(1)
            if key == PROFILE_PLACEHOLDER:
                return chosen.text
            if key.startswith("shared:"):
                return prompt.fragment_texts[key.removeprefix("shared:")]
            return match.group(0)  # an input: filled in the second pass

        with_shared = _PLACEHOLDER.sub(fill_shared, prompt.template)
        template_hash = hashlib.sha256(with_shared.encode("utf-8")).hexdigest()
        text = _PLACEHOLDER.sub(lambda m: values[m.group(1)], with_shared)
        return RenderedPrompt(
            prompt_id=prompt.id,
            version=prompt.version,
            task_kind=prompt.task_kind,
            text=text,
            schema=prompt.schema,
            fragments=dict(prompt.fragments),
            profile=chosen,
            template_hash=template_hash,
            verifiers=prompt.verifiers,
            forbidden_terms=prompt.forbidden_terms,
        )

    @staticmethod
    def _input_text(prompt: Prompt, name: str, value: str) -> str:
        if value.strip():
            return value
        if prompt.empty_input_text is None:
            raise PromptError(f"{prompt.id}: input {name} is empty; nothing was sent.")
        return prompt.empty_input_text

    # --- checks over the whole folder ---------------------------------------------------------

    def check_all(self) -> list[str]:
        """Every problem in the active prompts, in words. An empty list means every active prompt
        loads: its meta, schema, pinned fragments and placeholders are consistent."""
        problems: list[str] = []
        for prompt_id in self.active_ids():
            try:
                self.load(prompt_id)
            except PromptError as error:
                problems.append(str(error))
        return problems

    # --- files --------------------------------------------------------------------------------

    def _fragment(self, prompt_id: str, name: str, version: int) -> str:
        path = self._dir / "_shared" / name / f"v{version}.md"
        text = self._read_text(path, f"{prompt_id}: shared fragment {name} v{version}")
        if _PLACEHOLDER.search(text):
            raise PromptError(f"Shared fragment {name} v{version} must not contain a placeholder.")
        return text.strip()

    @staticmethod
    def _read_text(path: Path, what: str) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise PromptError(f"{what} is missing.") from None
        except OSError, UnicodeDecodeError:
            raise PromptError(f"{what} cannot be read as UTF-8 text.") from None

    def _read_json(self, path: Path, what: str) -> JsonValue:
        try:
            value: JsonValue = json.loads(self._read_text(path, what))
        except ValueError:
            raise PromptError(f"{what} is not valid JSON.") from None
        return value

    @staticmethod
    def _check_meta(prompt_id: str, number: int, meta: Mapping[str, JsonValue]) -> None:
        if meta.get("id") != prompt_id:
            raise PromptError(f"{prompt_id} v{number}: meta.json names a different prompt id.")
        if meta.get("version") != number or isinstance(meta.get("version"), bool):
            raise PromptError(f"{prompt_id} v{number}: meta.json names a different version.")
        if meta.get("task_kind") not in TASK_KINDS:
            raise PromptError(f"{prompt_id} v{number}: task_kind must be one of {TASK_KINDS}.")
        if not isinstance(meta.get("pipeline"), str):
            raise PromptError(f"{prompt_id} v{number}: meta.json names no pipeline.")


def _task_kind(value: object) -> TaskKind:
    if value == "generate":
        return "generate"
    if value == "extract":
        return "extract"
    if value == "chat":
        return "chat"
    raise PromptError(f"task_kind must be one of {TASK_KINDS}.")


def _check_prompt_id(prompt_id: str) -> None:
    if not PROMPT_ID_PATTERN.fullmatch(prompt_id):
        raise PromptError("A prompt id looks like p03.extract_steps.")


def _highest_version(directory: Path) -> int:
    found = [
        int(path.stem[1:])
        for path in directory.glob("v*.md")
        if path.stem[1:].isdigit() and int(path.stem[1:]) > 0
    ]
    if not found:
        raise PromptError("The profile folder holds no v<N>.md file.")
    return max(found)


def _string_list(
    prompt_id: str,
    number: int,
    meta: Mapping[str, JsonValue],
    key: str,
    *,
    required: bool = True,
) -> list[str]:
    value = meta.get(key)
    if value is None and not required:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise PromptError(f"{prompt_id} v{number}: meta.json '{key}' must be a list of text.")
    return [item for item in value if isinstance(item, str)]


def _pinned_fragments(prompt_id: str, number: int, meta: Mapping[str, JsonValue]) -> dict[str, int]:
    raw = meta.get("shared_fragments")
    if not isinstance(raw, dict):
        raise PromptError(f"{prompt_id} v{number}: meta.json 'shared_fragments' must be a map.")
    pinned: dict[str, int] = {}
    for name, version in raw.items():
        if not FRAGMENT_PATTERN.fullmatch(name):
            raise PromptError(f"{prompt_id} v{number}: '{name}' is not a fragment name.")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise PromptError(f"{prompt_id} v{number}: fragment {name} has no pinned version.")
        pinned[name] = version
    return pinned


def _check_placeholders(
    prompt_id: str,
    number: int,
    template: str,
    fragments: Mapping[str, int],
    inputs: list[str],
) -> set[str]:
    """Every placeholder in the template is a pinned fragment, the profile or a declared input.
    Returns the declared inputs the template uses."""
    used: set[str] = set()
    for match in _PLACEHOLDER.finditer(template):
        key = match.group(1)
        if key == PROFILE_PLACEHOLDER:
            continue
        if key.startswith("shared:"):
            if key.removeprefix("shared:") not in fragments:
                raise PromptError(
                    f"{prompt_id} v{number}: {key} is used but is not pinned in meta.json."
                )
        elif key in inputs:
            used.add(key)
        else:
            raise PromptError(
                f"{prompt_id} v{number}: the placeholder {{{{{key}}}}} is not declared."
            )
    return used


def _refuse_closing_tags(prompt: Prompt, name: str, value: str) -> None:
    for tag in prompt.block_tags:
        # Whitespace and a self-closing slash do not stop a reader taking it for the tag.
        if re.search(rf"<\s*/?\s*{re.escape(tag)}\b", value, re.IGNORECASE):
            raise PromptError(
                f"{prompt.id}: input {name} contains the tag <{tag}>, which would end or open a "
                "data block of the prompt. Nothing was sent."
            )

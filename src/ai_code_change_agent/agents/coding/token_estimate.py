"""Token estimate for the agent's context management, aware of attachment blocks.

LangChain's `count_tokens_approximately` counts a PDF `file` block as the length of its repr, i.e.
the base64 text (a 450 KB PDF looked like ~150k tokens), and every image as a flat 85. Deep Agents'
summarisation and the context-editing middleware compare that number with the model's context
window, so a modest PDF was summarised away or ended the run with ContextOverflowError, while many
images were under-counted. This counter keeps the library's arithmetic for text and replaces each
media block by the same estimate the attachment collector uses (domain/attachments.py): a PDF as
pages x PDF_TOKENS_PER_PAGE, an image as ceil(w/28) x ceil(h/28) from its header, capped.

Each distinct block is decoded once. The memo is keyed by the SHA-256 digest of the block and holds
only that 32-byte digest and an integer: no base64 text or bytes outlive the call. Nothing here logs
or raises with content.
"""

import base64
import binascii
import hashlib
import math
from collections import OrderedDict
from collections.abc import Iterable, Mapping
from functools import partial
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, convert_to_messages
from langchain_core.messages.utils import MessageLikeRepresentation, count_tokens_approximately

from ai_code_change_agent.domain import attachments as rules

# Same tuning as LangChain's summarisation default for Anthropic chat models (chars per token
# measured against Claude's token-counting API); other providers keep the library default.
_ANTHROPIC_CHARS_PER_TOKEN = 3.3
_DOCUMENT_TYPES = frozenset({"file", "document"})
_IMAGE_TYPES = frozenset({"image", "image_url"})
_MEMO_SIZE = 256
_memo: OrderedDict[bytes, int] = OrderedDict()


def media_block(block: object) -> tuple[str, str | None, str | None] | None:
    """(kind, mime type, base64 text) of an image or document block, or None for other blocks.
    Understands LangChain standard blocks, Anthropic `source` blocks and data URLs."""
    if not isinstance(block, Mapping):
        return None
    kind = block.get("type")
    if kind in _DOCUMENT_TYPES:
        kind = "document"
    elif kind in _IMAGE_TYPES:
        kind = "image"
    else:
        return None
    mime = block.get("mime_type")
    data = block.get("base64") or block.get("data")
    source = block.get("source")
    if data is None and isinstance(source, Mapping):
        data = source.get("data")
        mime = mime or source.get("media_type")
    url = block.get("url") or block.get("image_url")
    if isinstance(url, Mapping):
        url = url.get("url")
    if data is None and isinstance(url, str) and url.startswith("data:") and "," in url:
        header, data = url[5:].split(",", 1)
        mime = mime or header.split(";", 1)[0]
    return (
        str(kind),
        mime if isinstance(mime, str) else None,
        data if isinstance(data, str) and data else None,
    )


def media_tokens(kind: str, mime: str | None, data: str | None) -> int:
    """The estimate for one media block (memoised by digest; see the module docstring)."""
    if data is None:  # a URL or an empty block: nothing to measure, assume the worst
        return rules.IMAGE_TOKENS_MAX if kind == "image" else rules.PDF_TOKENS_PER_PAGE
    key = hashlib.sha256(f"{kind}\0{mime}\0".encode() + data.encode("ascii", "replace")).digest()
    if key in _memo:
        _memo.move_to_end(key)
        return _memo[key]
    try:
        content = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        content = None  # not valid base64: estimate from the size, never count it as text
    if kind == "document":
        if content is None:
            pages = max(1, math.ceil(len(data) * 3 // 4 / rules.PDF_BYTES_PER_PAGE_ESTIMATE))
            tokens = pages * rules.PDF_TOKENS_PER_PAGE
        else:
            tokens = rules.pdf_tokens(content)
    else:
        image_type = (mime or "").lower() if content is None else rules.sniff_image_type(content)
        tokens = (
            rules.image_tokens(image_type, content)
            if content is not None and image_type
            else rules.IMAGE_TOKENS_MAX
        )
    _memo[key] = tokens
    if len(_memo) > _MEMO_SIZE:
        _memo.popitem(last=False)
    return tokens


def count_tokens(
    messages: Iterable[MessageLikeRepresentation],
    *,
    tools: list[Any] | None = None,
    attachments: bool = True,
    **kwargs: Any,
) -> int:
    """`count_tokens_approximately` (same keyword arguments, including `tools`,
    `chars_per_token` and `use_usage_metadata_scaling`), except that image and document blocks
    count as their estimate instead of a flat figure or their base64 length. With
    `attachments=False` the Story's attachments (media in human messages) count 0; screenshots in
    tool results still count. A prompt without media blocks is counted exactly as the library
    counts it."""
    converted = convert_to_messages(messages)
    media = 0
    counted: list[BaseMessage] = []
    for message in converted:
        content = message.content
        if isinstance(content, list) and any(media_block(b) for b in content):
            kept: list[str | dict[Any, Any]] = []
            for block in content:
                found = media_block(block)
                if found is None:
                    kept.append(block)
                elif attachments or not isinstance(message, HumanMessage):
                    media += media_tokens(*found)
            message = message.model_copy(update={"content": kept})
        counted.append(message)
    # The library may scale its count by the provider-reported usage (at most x1.25); the media
    # estimates are already upper bounds, so they are added after that scaling.
    return count_tokens_approximately(counted, tools=tools, **kwargs) + media


def summarization_token_counter(model: BaseChatModel) -> Any:
    """The counter for Deep Agents' summarisation, tuned like LangChain's default for this model
    (usage-metadata scaling on; 3.3 characters per token for Anthropic chat models)."""
    if model._llm_type.startswith("anthropic-chat"):
        return partial(
            count_tokens,
            use_usage_metadata_scaling=True,
            chars_per_token=_ANTHROPIC_CHARS_PER_TOKEN,
        )
    return partial(count_tokens, use_usage_metadata_scaling=True)


# Old tool outputs are cleared when the conversation WITHOUT the Story's attachments passes the
# trigger: clearing tool outputs cannot shrink the attachments, so counting them would clear every
# turn once attachments alone approach the trigger (they may use half the window).
count_tokens_without_attachments = partial(count_tokens, attachments=False)

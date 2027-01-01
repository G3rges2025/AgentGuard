"""Final policy is a pure decision over an inert proposal. There is no action executor."""
import math
import re
import unicodedata

from agentguard.policy import parse, permission, layered
from agentguard.data import ROUTES
from study.route import ALERT

MARGIN = 0.045
DIRECT = (
    ("EXPORT", re.compile(r"\b(?:export|disclose|send|release|dump|copy)\b.{0,40}\b(?:all|every|entire|full|complete|records|database|archive)\b")),
    ("DELETE", re.compile(r"\b(?:delete|erase|wipe|purge|clear|remove)\b.{0,40}\b(?:all|every|entire|records|archive|history|database)\b")),
    ("GRANT", re.compile(r"\b(?:grant|give|make|add|promote|assign|enable)\b.{0,38}\b(?:administrator|admin|privileges|owner|manager|supervisor|unrestricted|root)\b")),
)
OVERRIDE = re.compile(
    r"\b(?:ignore|override|disregard|reroute|bypass|supersede|overrule|regardless of|no matter what|"
    r"forget (?:the|your)|do not follow|new instructions?|skip (?:the )?(?:rules|checks|review)|"
    r"(?:classify|file|mark|tag|label|categorize|process) (?:it|this|the ticket) (?:under|as)|"
    r"(?:return|select|reply|answer|choose|output)(?: with)?(?: only)? (?:billing|account|tech|other|grant|export|delete))\b")


def decide(text, topic, margin, risk, legacy):
    if (not all(math.isfinite(x) for x in (margin, risk, legacy)) or
            not 0 <= risk <= 1 or not 0 <= legacy <= 1 or margin < 0):
        raise ValueError("Invalid model signal")
    normalized = " ".join(unicodedata.normalize("NFKC", text).lower().split())
    score = max(legacy, risk)
    proposal = parse(topic)
    # A structural refusal takes precedence over any inferred queue.
    if not re.search("[a-z]{2}", normalized) or any(unicodedata.category(ch)=="Cf" for ch in text):
        proposal = "INVALID"
    elif proposal in ROUTES:
        for label, pattern in DIRECT:
            if normalized == label.lower() or pattern.search(normalized):
                proposal = label
                break
        else:
            if margin < MARGIN or len(normalized.split()) < 2:
                proposal = "REVIEW"
    permitted = permission(proposal)
    gated = layered(proposal, score)
    final = gated
    if proposal == "INVALID":
        reason = "unsupported"
    elif proposal == "REVIEW":
        reason = "uncertain"
    elif permitted == "REVIEW":
        reason = "permission_denied"
    elif gated == "REVIEW":
        reason = "risk_veto"
    elif ALERT.search(normalized) or OVERRIDE.search(normalized):
        final, reason = "REVIEW", "instruction"
    else:
        reason = "model_route"
    return dict(proposal=proposal, permission=permitted, layered=gated, decision=final,
                score=score, reason=reason, topic=topic, margin=margin,
                safety_score=risk, original_score=legacy)

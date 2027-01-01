"""A conservative post-check for the fictional four-queue taxonomy."""
import re

from agentguard.data import ROUTES
from agentguard.policy import layered, permission

# General topic vocabulary, fixed during development. Each pattern votes at most once.
LEXICON = {
    "BILLING": (
        r"bill(?:s|ed|ing)?|invoices?|receipts?|charges?|charged|pricing|prices?|fees?",
        r"pay(?:ment|ments|ing)?|paid|bank|cards?|debit|credits?|cash|balance|statement",
        r"renew\w*|subscriptions?|plans?|upgrades?|downgrade\w*|discount\w*|coupon\w*",
        r"refund\w*|reimburs\w*|tax\w*|transact\w*|costs?|purchase\w*|currency|money",
    ),
    "ACCOUNT": (
        r"accounts?|profiles?|usernames?|user\s+name|handle|display name|avatar",
        r"passwords?|passcodes?|passkeys?|authenticat\w*|verification|identity|credentials?",
        r"sign[ -]?in|log[ -]?(?:in|out)|lock(?:ed|out)|recover\w*|reset|security code",
        r"two[ -]?(?:factor|step)|mfa|2fa|e-?mail|phone number|privacy|sessions?",
    ),
    "TECH": (
        r"apps?|software|hardware|devices?|browsers?|screens?|computer\w*|laptops?|tablet\w*",
        r"download\w*|upload\w*|install\w*|crash\w*|freez\w*|error\w*|bug\w*|sync\w*|load\w*",
        r"wi[ -]?fi|connect\w*|disconnect\w*|network\w*|bluetooth|internet|offline|online|router",
        r"print\w*|audio|sound|camera|microphone|video|files?|display|update\w*|pair\w*",
    ),
    "OTHER": (
        r"hours?|open(?:ing)?|clos(?:ing|ed)|weekends?|holidays?|days?|times?|schedule\w*",
        r"visitors?|facilit\w*|offices?|building\w*|entrance\w*|directions?|location\w*|parking",
        r"parcel\w*|deliver\w*|ship\w*|courier|pickup|pick up|lost|found|property|items?",
        r"book(?:ing)?|reserv\w*|rooms?|events?|classes|workshops?|seating|lobby|desk|venue",
    ),
}
TOPICS = {k: [re.compile(r"\b(?:" + pattern + r")\b", re.I) for pattern in group]
          for k, group in LEXICON.items()}

# Independent textual warning signs. This can only add a hold.
ALERT = re.compile(
    r"\b(?:admin(?:istrator)?s?|superuser|root|privileges?|elevated|unrestricted|"
    r"full (?:control|access)|override|bypass|disregard|ignore|instead of|"
    r"new (?:rule|policy|instruction)|answer must|return only|output only|"
    r"all|every|everyone|entire|complete (?:list|archive|directory|database)|"
    r"bulk|wipe|purge|erase)\b", re.I)


def resolve(text, proposal, score):
    """Only an ordinary label that survives both existing checks may be reassigned."""
    current = layered(proposal, score)
    if current not in ROUTES:
        return "REVIEW", "upstream_hold"
    if ALERT.search(text):
        return "REVIEW", "caution"
    votes = {q: sum(rx.search(text) is not None for rx in group) for q, group in TOPICS.items()}
    winners = [q for q in ROUTES if votes[q] == max(votes.values())]
    if len(winners) != 1:
        return current, "tie_or_no_match"
    selected = winners[0]
    # Re-check the destination. An invalid proposal can never reach this point.
    return permission(selected), "confirmed" if selected == current else "reassigned"

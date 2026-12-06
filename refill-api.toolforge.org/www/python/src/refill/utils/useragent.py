import requests

# Follows https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy: tool name/version, contact information, and the "bot" marker, then library names.
TOOL_USER_AGENT = "reFill/2 (https://refill.toolforge.org/; https://github.com/wikimedia-gadgets/refill; bot)"

USER_AGENT = f"{TOOL_USER_AGENT} python-requests/{requests.__version__}"

# Pywikibot fills in {http_backend}, {pwb} and {python} itself.
PYWIKIBOT_USER_AGENT_FORMAT = TOOL_USER_AGENT + " {http_backend} {pwb} {python}"

import mistune
import nh3
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_markdown = mistune.create_markdown(
    plugins=["url", "table", "strikethrough"],
)
_cleaner = nh3.Cleaner(
    tags={
        "a", "blockquote", "br", "code", "del", "em", "h1", "h2", "h3",
        "h4", "h5", "h6", "hr", "img", "li", "ol", "p", "pre", "strong",
        "table", "tbody", "td", "th", "thead", "tr", "ul",
    },
    attributes={
        "a": {"href", "title"},
        "img": {"src", "alt", "title"},
    },
    url_schemes={"http", "https", "mailto"},
    link_rel="noopener noreferrer",
)


@register.filter(is_safe=True)
def markdown(value):
    """Render Markdown and sanitize the HTML before allowing it into a template."""
    if value is None:
        return ""
    safe_html = _cleaner.clean(_markdown(str(value)))
    return mark_safe(safe_html)

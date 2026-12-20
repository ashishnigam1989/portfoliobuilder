"""Public URL assembly. The platform domain stays configuration (OQ-PROD-01)."""


def reachable_urls(
    *,
    platform_domain: str,
    slug: str | None,
    path_enabled: bool,
    subdomain_enabled: bool,
    canonical_mode: str,
) -> dict[str, str | None]:
    path_url = f"https://{platform_domain}/{slug}" if slug and path_enabled else None
    subdomain_url = f"https://{slug}.{platform_domain}" if slug and subdomain_enabled else None
    canonical: str | None
    used: str
    if canonical_mode == "SUBDOMAIN" and subdomain_url is not None:
        canonical = subdomain_url
        used = "SUBDOMAIN"
    elif canonical_mode == "PATH" and path_url is not None:
        canonical = path_url
        used = "PATH"
    elif subdomain_url is not None:
        canonical = subdomain_url
        used = "SUBDOMAIN"
    elif path_url is not None:
        canonical = path_url
        used = "PATH"
    else:
        canonical = None
        used = canonical_mode
    return {
        "canonical_url": canonical,
        "path_url": path_url,
        "subdomain_url": subdomain_url,
        "custom_domain_url": None,
        "canonical_url_mode": used,
    }


def redirect_url(
    *,
    platform_domain: str,
    slug: str,
    path_enabled: bool,
    subdomain_enabled: bool,
    canonical_mode: str,
) -> str | None:
    urls = reachable_urls(
        platform_domain=platform_domain,
        slug=slug,
        path_enabled=path_enabled,
        subdomain_enabled=subdomain_enabled,
        canonical_mode=canonical_mode,
    )
    canonical = urls["canonical_url"]
    return canonical if isinstance(canonical, str) else None

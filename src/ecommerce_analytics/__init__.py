"""E-commerce analytics platform: ELT pipeline package.

Layout follows Clean Architecture:
    domain/          - Enterprise-wide business entities & rules (no dependencies)
    application/      - Use cases orchestrating domain objects (depends on domain only)
    infrastructure/   - Framework/DB/IO details implementing application interfaces
    config/           - Environment-driven settings
    container.py      - Composition root / dependency injection wiring
    cli.py            - Entrypoint
"""

__version__ = "1.0.0"

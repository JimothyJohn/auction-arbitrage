"""Utility functions for web scraping optimization."""

from playwright.async_api import Page, Route


async def setup_fast_page(page: Page):
    """Configure a page for fast scraping by blocking unnecessary resources.

    Args:
        page: Playwright page object
    """
    # Block unnecessary resource types
    async def route_handler(route: Route):
        resource_type = route.request.resource_type

        # Block images, fonts, media, and other heavy resources
        if resource_type in ['image', 'font', 'media', 'stylesheet', 'websocket']:
            await route.abort()
        else:
            await route.continue_()

    # Apply route handler to block resources
    await page.route("**/*", route_handler)

    # Additional performance optimizations
    # Disable animations and transitions
    await page.add_init_script("""
        // Speed up animations
        document.addEventListener('DOMContentLoaded', () => {
            const style = document.createElement('style');
            style.textContent = `
                *, *::before, *::after {
                    animation-duration: 0s !important;
                    animation-delay: 0s !important;
                    transition-duration: 0s !important;
                    transition-delay: 0s !important;
                }
            `;
            document.head.appendChild(style);
        });
    """)

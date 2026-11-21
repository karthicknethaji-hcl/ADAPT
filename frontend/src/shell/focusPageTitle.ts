// Put focus on the page's title, or on the content area if the page has none. It is used after a
// route change and after a control that removed itself from the page (a dismissed banner, a button
// that started a reload), so keyboard focus is never lost to the page body (spec 01 FND-17).
export function focusPageTitle(): void {
  const target =
    document.querySelector<HTMLElement>("main h1") ?? document.querySelector<HTMLElement>("main");
  if (!target) return;
  if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  target.focus();
}

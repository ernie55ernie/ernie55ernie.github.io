(() => {
  const content = document.querySelector("article.post .post-content");
  const elements = content.querySelectorAll("h1, h2, h3, h4, h5, h6, table");
  const scrollAreas = [];
  let sectionTitle = "";

  for (const element of elements) {
    if (element.tagName !== "TABLE") {
      if (!element.closest("table")) {
        sectionTitle = element.textContent.trim();
      }
      continue;
    }

    const table = element;
    if (table.closest(".rouge-table, .highlight, .table-scroll")) {
      continue;
    }

    const scrollArea = document.createElement("div");
    const caption = table.caption?.textContent.trim();
    const tableName = `table ${scrollAreas.length + 1}`;
    const label = caption || (sectionTitle ? `${sectionTitle}, ${tableName}` : `Article ${tableName}`);

    scrollArea.className = "table-scroll";
    scrollArea.setAttribute("role", "group");
    scrollArea.setAttribute("aria-label", label);
    table.before(scrollArea);
    scrollArea.append(table);
    scrollAreas.push(scrollArea);
  }

  if (scrollAreas.length === 0) {
    return;
  }

  const updateTabStops = () => {
    for (const scrollArea of scrollAreas) {
      scrollArea.tabIndex = scrollArea.scrollWidth > scrollArea.clientWidth ? 0 : -1;
    }
  };

  updateTabStops();

  if (typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(updateTabStops);
    for (const scrollArea of scrollAreas) {
      observer.observe(scrollArea);
      observer.observe(scrollArea.firstElementChild);
    }
  } else {
    window.addEventListener("resize", updateTabStops);
    window.addEventListener("load", updateTabStops, { once: true });
  }
})();

function styleMemeUsernames(root = document) {
    if (!root || root.nodeType !== 1) {
        return;
    }
    const scope = root.matches?.("[data-username-color]") ? [root] : [];
    const nested = root.querySelectorAll?.("[data-username-color]") || [];
    for (const element of [...scope, ...nested]) {
        element.style.color = element.getAttribute("data-username-color");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    styleMemeUsernames();
});

document.addEventListener("fx:after-swap", (event) => {
    for (const node of event.detail.nodes || []) {
        styleMemeUsernames(node);
    }
});

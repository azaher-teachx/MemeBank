function csrfHeaders() {
    const token = document.querySelector('meta[name="csrf-token"]')?.content;
    const header = document.querySelector('meta[name="csrf-header"]')?.content || "X-CSRFToken";
    const headers = { "X-FX-Request": "true" };
    if (token) {
        headers[header] = token;
    }
    return headers;
}

document.addEventListener("click", (event) => {
    const replyToggle = event.target.closest("[data-role=comment-reply-toggle]");
    if (replyToggle) {
        const comment = replyToggle.closest(".comment");
        const box = comment?.querySelector(":scope > .comment-content > [data-role=comment-reply-box]");
        if (box) {
            box.hidden = !box.hidden;
            if (!box.hidden) {
                box.querySelector("textarea")?.focus();
            }
        }
        return;
    }

    const replyCancel = event.target.closest("[data-role=comment-reply-cancel]");
    if (replyCancel) {
        const box = replyCancel.closest("[data-role=comment-reply-box]");
        if (box) {
            box.hidden = true;
        }
        return;
    }

    const editToggle = event.target.closest("[data-role=comment-edit-toggle]");
    if (editToggle) {
        const comment = editToggle.closest(".comment");
        const body = comment?.querySelector(":scope > .comment-content > [data-role=comment-body]");
        const form = comment?.querySelector(":scope > .comment-content > [data-role=comment-edit-form]");
        if (body && form) {
            body.hidden = true;
            form.hidden = false;
            form.querySelector("textarea")?.focus();
        }
        return;
    }

    const editCancel = event.target.closest("[data-role=comment-edit-cancel]");
    if (editCancel) {
        const comment = editCancel.closest(".comment");
        const body = comment?.querySelector(":scope > .comment-content > [data-role=comment-body]");
        const form = comment?.querySelector(":scope > .comment-content > [data-role=comment-edit-form]");
        if (body && form) {
            form.hidden = true;
            body.hidden = false;
        }
        return;
    }

    const previewBtn = event.target.closest("[data-role=comment-preview-btn]");
    if (previewBtn) {
        event.preventDefault();
        const form = previewBtn.closest("form");
        const slot = form?.querySelector("[data-role=comment-preview-slot]");
        const textarea = form?.querySelector(".comment-body-input");
        if (!slot || !textarea) {
            return;
        }
        const body = new FormData();
        body.append("body", textarea.value || "");
        const csrf = form.querySelector("input[name=csrf_token]")?.value;
        if (csrf) {
            body.append("csrf_token", csrf);
        }
        fetch("/comments/preview", {
            method: "POST",
            headers: csrfHeaders(),
            body,
            credentials: "same-origin",
        })
            .then(async (response) => {
                const html = await response.text();
                slot.innerHTML = html;
            })
            .catch(() => {
                slot.innerHTML = '<p class="text-danger mb-0">Preview failed.</p>';
            });
    }
});

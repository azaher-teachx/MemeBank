let tagify = null;

document.addEventListener("DOMContentLoaded", () => {
    const tags_input = document.getElementById("tags");
    // Reject commas and overlong values; commas separate multi-tag searches in URLs.
    tagify = new Tagify(tags_input, {
        pattern: /^[^,]{1,100}$/,
    });

    tagify.on("invalid", (event) => {
        const raw = String(event.detail?.data?.value || "").trim().replace(/^#+/, "");
        if (raw.length > 100) {
            showUploadError("Tags cannot be longer than 100 characters.");
        } else {
            showUploadError("Tags cannot be empty or contain commas.");
        }
    });

    const file_upload = document.getElementById("file-upload");
    file_upload.addEventListener("change", readURL);

    const form = document.querySelector("form.upload-form");
    if (form) {
        form.addEventListener("submit", (event) => {
            const values = tagify.value || [];
            const invalid = values.find((tag) => {
                const text = String(tag.value || "").trim().replace(/^#+/, "");
                return !text || text.length > 100 || text.includes(",");
            });
            if (invalid) {
                event.preventDefault();
                event.stopPropagation();
                const text = String(invalid.value || "").trim().replace(/^#+/, "");
                const message = text.length > 100
                    ? "Tags cannot be longer than 100 characters."
                    : "Tags cannot be empty or contain commas.";
                showUploadError(message);
            }
        });
    }
});

function showUploadError(message) {
    let container = document.getElementById("messages-container");
    if (!container) {
        return;
    }
    const alert = document.createElement("div");
    alert.className = "alert alert-danger alert-dismissible fade show mb-0";
    alert.setAttribute("role", "alert");
    alert.innerHTML =
        `<div>Error in the Tags field - ${message}</div>` +
        `<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>`;
    container.replaceChildren(alert);
}

function readURL() {
    if (this.files && this.files[0]) {
        var reader = new FileReader();

        reader.onload = function (e) {
            document.getElementById("imageResult").setAttribute("src", e.target.result);
        };
        reader.readAsDataURL(this.files[0]);
    }
}

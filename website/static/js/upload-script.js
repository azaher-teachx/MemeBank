let tagify = null;

document.addEventListener("DOMContentLoaded", () => {
    const tags_input = document.getElementById("tags");
    // Reject commas in tag values; commas separate multi-tag searches in URLs.
    tagify = new Tagify(tags_input, {
        pattern: /^[^,]+$/,
    });

    const file_upload = document.getElementById("file-upload");
    file_upload.addEventListener("change", readURL);
});

function readURL() {
    if (this.files && this.files[0]) {
        var reader = new FileReader();

        reader.onload = function (e) {
            document.getElementById("imageResult").setAttribute("src", e.target.result);
        };
        reader.readAsDataURL(this.files[0]);
    }
  }

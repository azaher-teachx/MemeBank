import { throttle, isInViewport } from "./utils.js";

let csrfToken = null;
let last_meme_id = null;
let all_memes_loaded = false;
let page_load_in_flight = false;

document.addEventListener("DOMContentLoaded", () => {
    styleMemeUsernames();
    const memes_container = document.getElementById("memes");
    if (memes_container !== null) {
        last_meme_id = retrieveLastMemeId(memes_container);
        const scroll_handler = throttle(load_new_page, 100);
        memes_container.addEventListener("scroll", scroll_handler, {passive: true });
        // Also listen on window in case the page itself scrolls (e.g. profile).
        window.addEventListener("scroll", scroll_handler, {passive: true });
    }

    csrfToken = document.querySelector('meta[name=csrf-token]').content;

    bindLikeButtons(document);
});

function styleMemeUsernames(root = document) {
    const memesUsername = root.querySelectorAll("[data-username-color]");
    for (const element of memesUsername) {
        element.style.color = element.getAttribute('data-username-color');
    }
}

function bindLikeButtons(root = document) {
    const like_buttons = root.querySelectorAll("[data-role=like-button]");
    for (const like_button of like_buttons) {
        like_button.addEventListener("click", toggleLike);
    }
}

/**
@param {HTMLElement} memes_container - meme container
*/
function retrieveLastMemeId(memes_container) {
    if (memes_container.childElementCount === 0) {
        return null;
    }
    const new_last_meme_id = Array.from(memes_container.children).reduce((min, child) => {
        const value = parseInt(child.getAttribute('data-meme-id'), 10);
        return !Number.isNaN(value) && value < min ? value : min;
    }, Infinity);
    if (new_last_meme_id === Infinity) {
        throw new Error("The retrieval of the last meme ID has resulted in Infinity. This should not happen.");
    }
    return new_last_meme_id;
}

/**
 * 
 * @param {HTMLElement} parent - the parent element to check
 */
function isAllChildrenAlerts(parent) {
    for (const child of parent.children) {
        if (child.getAttribute('role') !== "alert") {
            return false;
        }
    }
    return true;
}

async function toggleLike() {
    if (csrfToken === null) {
        throw new Error("The CSRF token is null! This should never happen.");
    }

    const memeId = parseInt(this.getAttribute("data-meme-id"), 10);
    if (Number.isNaN(memeId)) {
        throw new Error("The element that triggered this function does not have the 'data-meme-id property set correctly.'");
    }

    const requestData = new FormData();
    requestData.append('id', memeId);

    const response = await fetch('/api/toggleLike', {
        method: 'POST',
        headers: {
            "X-CSRFToken": csrfToken
        },
        body: requestData
    });

    if (response.status === 401) {
        window.location.assign("/login");
        return;
    }

    const responseContent = await response.text();
    const newDoc = new DOMParser().parseFromString(responseContent, "text/html");
    if (!response.ok) {
        if (!isAllChildrenAlerts(newDoc.body)) {
            throw new Error("The call to the toggleLike API did not complete successfully and returned an unexpected result.");
        }
        const messagesContainer = document.getElementById("messages-container");
        messagesContainer.innerHTML += responseContent;
        return;
    }

    const newButton = newDoc.body.firstChild;
    newButton.addEventListener("click", toggleLike);
    this.replaceWith(newButton);
}

async function load_new_page() {
    if (all_memes_loaded === true || page_load_in_flight === true) {
        return;
    }

    if (last_meme_id === null) {
        return;
    }

    const meme = document.querySelector(`#memes [data-meme-id='${last_meme_id}']`)
    if (!meme || isInViewport(meme) === false) {
        return;
    }

    let url = window.location.pathname;
    if (window.location.search !== undefined && window.location.search !== '') {
        url += window.location.search + '&last_id=' + last_meme_id;
    } else {
        url += '?last_id=' + last_meme_id;
    }

    page_load_in_flight = true;
    try {
        const response = await fetch(url);
        if (!response.ok) {
            all_memes_loaded = true;
            throw new Error(`Failed to load a new page of memes. Error: ${response.statusText}`);
        }
        const responseText = await response.text();
        if (responseText.trim() === '') {
            all_memes_loaded = true;
            return;
        }
        const newDoc = new DOMParser().parseFromString(responseText, "text/html");
        const memes = document.getElementById('memes');
        const fragment = document.createDocumentFragment();
        const addedNodes = [];
        for (const child of Array.from(newDoc.body.children)) {
            fragment.appendChild(child);
            addedNodes.push(child);
        }
        last_meme_id = retrieveLastMemeId(newDoc.body);
        memes.appendChild(fragment);
        for (const node of addedNodes) {
            styleMemeUsernames(node);
            bindLikeButtons(node);
        }
    } finally {
        page_load_in_flight = false;
    }
}

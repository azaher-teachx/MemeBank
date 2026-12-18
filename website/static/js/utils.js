/**
 * 
 * @param {*} callback - the function to call if delay has passed since last call 
 * @param {*} delay - delay to wait before allowing another call to callback
 * @returns a function with the throttle applied.
 */
export function throttle(callback, delay) {
  let lastCall = 0;
  return function (...args) {
    const now = new Date().getTime();
    if (now - lastCall >= delay) {
      lastCall = now;
      callback(...args);
    }
  };
}

/**
 * Returns true if any part of the element is visible in the viewport.
 * Uses partial visibility so cards taller than the viewport still trigger pagination.
 *
 * @param {HTMLElement} element - the element to check
 * @returns {boolean}
 */
export function isInViewport(element) {
    const rect = element.getBoundingClientRect();
    const viewportHeight = window.innerHeight || document.documentElement.clientHeight;
    const viewportWidth = window.innerWidth || document.documentElement.clientWidth;
    return (
      rect.bottom > 0 &&
      rect.right > 0 &&
      rect.top < viewportHeight &&
      rect.left < viewportWidth
    );
}

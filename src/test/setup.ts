import "@testing-library/jest-dom";

// jsdom has no scrolling; the nav calls window.scrollTo on tab change.
window.scrollTo = () => undefined;

/**
 * Появление секций при прокрутке (Intersection Observer).
 * Уважает prefers-reduced-motion: сразу показывает всё без анимации.
 */
(function () {
    var reduced =
        window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function revealAll() {
        document.querySelectorAll(".js-reveal, .js-reveal-stagger").forEach(function (el) {
            el.classList.add("is-visible");
        });
    }

    if (reduced) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", revealAll);
        } else {
            revealAll();
        }
        return;
    }

    function init() {
        var els = document.querySelectorAll(".js-reveal, .js-reveal-stagger");
        if (!els.length) return;

        var io = new IntersectionObserver(
            function (entries) {
                entries.forEach(function (en) {
                    if (en.isIntersecting) {
                        en.target.classList.add("is-visible");
                        io.unobserve(en.target);
                    }
                });
            },
            { root: null, rootMargin: "0px 0px -6% 0px", threshold: 0.06 }
        );

        els.forEach(function (el) {
            io.observe(el);
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();

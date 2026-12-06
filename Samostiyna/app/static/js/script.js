document.addEventListener("DOMContentLoaded", () => {
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

    document.querySelectorAll(".js-like-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const resp = await fetch(btn.dataset.url, {
                method: "POST",
                headers: { "X-CSRFToken": csrfToken },
            });
            if (!resp.ok) return;
            const data = await resp.json();
            const countEl = btn.querySelector(".js-like-count");
            if (countEl) countEl.textContent = data.likes_count;
            btn.classList.toggle("btn-danger", data.liked);
            btn.classList.toggle("btn-outline-danger", !data.liked);
        });
    });

    document.querySelectorAll(".js-bookmark-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const resp = await fetch(btn.dataset.url, {
                method: "POST",
                headers: { "X-CSRFToken": csrfToken },
            });
            if (!resp.ok) return;
            const data = await resp.json();
            const countEl = btn.querySelector(".js-bookmark-count");
            if (countEl) countEl.textContent = data.bookmarks_count;
            btn.classList.toggle("btn-info", data.bookmarked);
            btn.classList.toggle("text-white", data.bookmarked);
            btn.classList.toggle("btn-outline-info", !data.bookmarked);
        });
    });
});

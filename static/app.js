// Notice Helper: the browser side.
// Sends the message to /api/explain and shows the answer on the page.

const form = document.getElementById("explain-form");
const notice = document.getElementById("notice");
const counter = document.getElementById("counter");
const language = document.getElementById("language");
const submitButton = document.getElementById("submit");
const errorBox = document.getElementById("error");
const loading = document.getElementById("loading");
const result = document.getElementById("result");
const copyButton = document.getElementById("copy");

// Show things on the page 
function updateCounter() {
    counter.textContent = `${notice.value.length} / ${notice.maxLength}`;
}

function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
}

function showActions(items) {
    const list = document.getElementById("actions");
    list.replaceChildren();
    if (items.length === 0) {
        const li = document.createElement("li");
        li.textContent = "Nothing you need to do.";
        list.append(li);
        return;
    }

    for (const item of items) {
        const li = document.createElement("li");

        const task = document.createElement("span");
        task.textContent = item.task;

        const deadline = document.createElement("span");
        deadline.className = "deadline";
        deadline.textContent = item.deadline || "No deadline";

        li.append(task, deadline);
        list.append(li);
    }
}

function showTerms(terms) {
    const body = document.getElementById("terms");
    body.replaceChildren();

    for (const term of terms) {
        const row = document.createElement("tr");
        for (const value of [term.finnish, term.base_form, term.meaning]) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.append(cell);
        }
        body.append(row);
    }

    document.getElementById("terms-card").hidden = terms.length === 0;
}

function showReply(reply) {
    const card = document.getElementById("reply-card");
    if (!reply) {
        card.hidden = true;
        return;
    }
    document.getElementById("reply-text").textContent = reply.text;
    document.getElementById("reply-translation").textContent = reply.translation;
    card.hidden = false;
}

function showWarnings(warnings) {
    const list = document.getElementById("warnings");
    list.replaceChildren();
    for (const warning of warnings) {
        const li = document.createElement("li");
        li.textContent = warning;
        list.append(li);
    }
    document.getElementById("warnings-card").hidden = warnings.length === 0;
}

function showResult(data) {
    document.getElementById("summary").textContent = data.summary;
    showActions(data.action_items);
    showTerms(data.key_terms);
    showReply(data.reply_draft);
    showWarnings(data.warnings);

    const notes = [];
    if (data.masked_count > 0) {
        notes.push(`${data.masked_count} personal detail(s) hidden before sending to the AI.`);
    }
    if (data.demo) {
        notes.push("This is a demo answer, not based on your text.");
    }
    document.getElementById("masked").textContent = notes.join(" ");

    result.hidden = false;
    result.scrollIntoView({ behavior: "smooth" });
}

notice.addEventListener("input", updateCounter);

for (const button of document.querySelectorAll(".chip[data-text]")) {
    button.addEventListener("click", () => {
        notice.value = button.dataset.text;
        updateCounter();
    });
}

// Submit the form 
form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox.hidden = true;
    result.hidden = true;
    loading.hidden = false;
    submitButton.disabled = true;

    try {
        const payload = { text: notice.value, language: language.value };
        const body = JSON.stringify(payload);

        let response;
        try {
            response = await fetch("/api/explain", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: body,
            });
        } catch (error) {
            showError("Could not reach the server. Is Flask running?");
            return;
        }

        let data;
        try {
            data = await response.json();
        } catch (error) {
            data = {};
        }

        if (!response.ok) {
            showError(data.error || `The server returned an error (${response.status}).`);
            return;
        }

        showResult(data);
    } finally {
        loading.hidden = true;
        submitButton.disabled = false;
    }
});

//Copy the reply
copyButton.addEventListener("click", async () => {
    const text = document.getElementById("reply-text").textContent;
    try {
        await navigator.clipboard.writeText(text);
        copyButton.textContent = "Copied!";
    } catch (error) {
        copyButton.textContent = "Could not copy";
    }
    setTimeout(() => {
        copyButton.textContent = "Copy reply";
    }, 2000);
});
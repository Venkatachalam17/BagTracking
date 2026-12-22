const form = document.getElementById("upload-form");
const statusText = document.getElementById("status");
const resultSection = document.getElementById("result");
const countText = document.getElementById("baggage-count");
const frameText = document.getElementById("frame-count");
const outputVideo = document.getElementById("output-video");
const processButton = document.getElementById("process-button");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const formData = new FormData(form);
    processButton.disabled = true;
    statusText.textContent = "Processing video... Please wait.";
    resultSection.hidden = true;

    try {
        const response = await fetch("/process", {
            method: "POST",
            body: formData,
        });
        const data = await response.json();

        if (!response.ok || data.error) {
            throw new Error(data.error || "Unable to process the video.");
        }

        countText.textContent = data.baggage_count;
        frameText.textContent = `Processed ${data.frame_count} frames`;
        outputVideo.src = data.video_url;
        resultSection.hidden = false;
        statusText.textContent = "Processing complete.";
    } catch (error) {
        statusText.textContent = error.message;
    } finally {
        processButton.disabled = false;
    }
});

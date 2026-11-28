# Floor Plan to 3D

Give Codex a drawing of your home and it will build a 3D model you can walk through. You can ask it to move a desk, try a different sofa, or show the rooms with the walls lowered.

![Two rooms in the example studio, viewed from above with the walls lowered](docs/studio-view.png)

## Make your own model

1. **Open Codex** in the ChatGPT desktop app and choose a local folder where you want to keep your design. [Get the desktop app](https://chatgpt.com/download)
2. **Attach your floor plan** or put the drawing in that folder and tell Codex its filename. A readable photo, scan or PDF works. If there are no dimensions on the drawing, give one distance you know, such as the length of a bedroom wall.
3. **Copy the address of this GitHub page**, paste it into the message below, and send the message to Codex.

> Use the Floor Plan to 3D skill from this GitHub link: [paste the link here]. Turn my drawing into a home I can walk through. Check the measurements and flag any guesses. If I have ChatGPT Sites, publish a private website and give me the link. Otherwise give me a file called My Floor Plan.html that I can double-click.

Next time, open the same project and just describe your change.

### Prefer to download it or try an example first?

On this GitHub page, click the green **Code** button and choose **Download ZIP**. On Windows, right-click the download and choose **Extract All**. On a Mac, double-click the ZIP. Open **Example.html** inside the extracted folder to walk around the studio.

You can also use the download if Codex can’t open the GitHub link. Open the extracted folder containing **Example.html** as your Codex project, attach your drawing, and use the message above with “Use the floor-plan skill in this folder” as its first sentence.

## How do I open or share it?

**On ChatGPT Free or Go**, Codex can build the model on your computer, subject to your plan’s usage limits. Open **My Floor Plan.html** in your browser or send a copy to someone else. The file works offline. [OpenAI’s guide to Codex access](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)

**With ChatGPT Sites**, Codex can publish the model and give you a private link. Sites hosting is currently included with Plus and Pro. Some workspaces also have access. Open **Share** on the Site to choose who can view your home. Anyone can view a Site you choose to make public. [OpenAI’s guide to Sites access and sharing](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites)

## Explore your home

| To do this | Try this |
| --- | --- |
| Look around from above | Drag to rotate. Scroll or pinch to zoom. Hold **Space** and drag to move sideways. |
| See how rooms connect | Turn on **Cutaway walls** to lower the walls. |
| Stand inside a room | Choose **Walkthrough** or select a room. Drag to look around. Use **W A S D** to walk, or use the arrows on a touchscreen. |
| Go back to the overview | Choose **Orbit**, then **Fit plan**. |

## Ask for changes

Keep using the same chat. For example, say “Put a 140 × 70 cm desk against the study window. Keep the doorway clear and show me the updated model.” Give Codex the real furniture measurements if you know them.

For the first check, pick one measurement you can recognise on your drawing, such as a doorway width. Ask Codex to show the drawing value next to the model value. If you only have a photo without dimensions, you can start with an approximate model and give it a real measurement later.

[See the example floor plan](.agents/skills/floor-plan-to-3d/references/example/courtyard-studio.svg) · [Build details and measurement checks for contributors](docs/build-and-verify.md)

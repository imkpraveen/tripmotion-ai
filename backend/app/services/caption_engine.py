"""AI Caption and Storytelling Engine grounded strictly in project metadata and detected visual tags."""

from __future__ import annotations

from app.models.schemas import CaptionBundle, CaptionStyle, MediaItem, Project


_STYLE_TEMPLATES: dict[CaptionStyle, dict[str, str]] = {
    CaptionStyle.AESTHETIC: {
        "opening": "Chasing light in {place}",
        "closing": "Collecting moments, not things.",
        "short_pool": [
            "Golden light & quiet roads.",
            "Postcards from {place}.",
            "Soft skies, slow mornings.",
            "Where the light hits just right.",
            "Lost in the beauty of {place}.",
        ],
    },
    CaptionStyle.EMOTIONAL: {
        "opening": "Some journeys stay with you forever.",
        "closing": "Until we return to {place}.",
        "short_pool": [
            "A little closer to nature.",
            "Memories we'll never outgrow.",
            "Finding peace in unexpected places.",
            "Every frame holds a feeling.",
            "Heart full from {place}.",
        ],
    },
    CaptionStyle.MINIMAL: {
        "opening": "{place}",
        "closing": "{dates_or_title}",
        "short_pool": [
            "{place}.",
            "Stillness.",
            "In motion.",
            "Simple moments.",
            "Here & now.",
        ],
    },
    CaptionStyle.ADVENTUROUS: {
        "opening": "Into the wild of {place}",
        "closing": "The next trail awaits.",
        "short_pool": [
            "Out beyond the map.",
            "Miles of wonder in {place}.",
            "Chasing horizons.",
            "Built for the open road.",
            "Every turn worth taking.",
        ],
    },
    CaptionStyle.TRAVEL_INFLUENCER: {
        "opening": "POV: You finally made it to {place}",
        "closing": "Save this for your next trip!",
        "short_pool": [
            "Wait for the view at the end.",
            "This place feels unreal.",
            "Adding {place} to your bucket list.",
            "Main character energy in {place}.",
            "Can we talk about this view?",
        ],
    },
    CaptionStyle.DEVOTIONAL: {
        "opening": "Sacred stillness in {place}",
        "closing": "Grateful for every step.",
        "short_pool": [
            "Peace that words can't hold.",
            "Grace in every quiet corner.",
            "Blessed by the beauty of {place}.",
            "A moment of pure gratitude.",
            "Where the soul rests.",
        ],
    },
    CaptionStyle.CINEMATIC: {
        "opening": "{title} — {place}",
        "closing": "A Film by TripMotion AI",
        "short_pool": [
            "Through the lens of {place}.",
            "Scenes from a journey.",
            "Motion, light, and memory.",
            "Chapter by chapter.",
            "Frames from {place}.",
        ],
    },
}


_SCENE_CAPTIONS: dict[str, str] = {
    "beach": "Salt air & coastal horizons",
    "waterfront": "Reflections along the water",
    "mountains": "Above the clouds & ridges",
    "nature": "Wrapped in living green",
    "sunset": "When the sky turns to gold",
    "night": "After dark in the city",
    "architecture": "Timeless lines & craftsmanship",
    "people": "Shared smiles along the way",
    "portrait": "A quiet frame in time",
    "landscape": "Wide open horizons",
}


def generate_captions(
    project: Project,
    selected_media: list[MediaItem],
    style: CaptionStyle,
) -> CaptionBundle:
    """Generate grounded, editable travel captions based only on actual project metadata and visual tags."""
    primary_place = project.locations[0] if project.locations else project.name
    all_places = ", ".join(project.locations) if project.locations else project.name
    dates_or_title = project.travel_dates or project.name

    tpl = _STYLE_TEMPLATES[style]
    opening = tpl["opening"].format(place=primary_place, title=project.name, dates_or_title=dates_or_title)
    closing = tpl["closing"].format(place=primary_place, title=project.name, dates_or_title=dates_or_title)

    # Location captions grounded in user-provided locations
    location_captions = [f"{loc}" for loc in project.locations] if project.locations else [project.name]

    # Short captions grounded in detected scene tags + style pool
    short_captions: list[str] = []
    seen_tags: set[str] = set()
    for item in selected_media:
        tags = (
            item.photo_analysis.scene_tags
            if item.photo_analysis
            else (item.video_analysis.scene_tags if item.video_analysis else [])
        )
        matched = None
        for t in tags:
            if t in _SCENE_CAPTIONS and t not in seen_tags:
                seen_tags.add(t)
                matched = _SCENE_CAPTIONS[t]
                break
        if matched:
            short_captions.append(matched)
        else:
            pool = tpl["short_pool"]
            short_captions.append(pool[len(short_captions) % len(pool)].format(place=primary_place))

    # Hashtags grounded in project locations and detected visual tags
    hashtags = ["#TripMotionAI", "#TravelReels", "#TravelStory"]
    for loc in project.locations[:4]:
        clean = "".join(ch for ch in loc.title() if ch.isalnum())
        if clean:
            hashtags.append(f"#{clean}")
    for tag in list(seen_tags)[:4]:
        hashtags.append(f"#{tag.replace('_', '').title()}")
    hashtags = list(dict.fromkeys(hashtags))

    ig_caption = (
        f"{opening}\n\n"
        f"{project.description.strip() + chr(10) + chr(10) if project.description.strip() else ''}"
        f"Locations: {all_places}\n"
        f"{closing}\n\n"
        + " ".join(hashtags)
    )

    return CaptionBundle(
        style=style,
        reel_title=project.name,
        opening_text=opening,
        closing_text=closing,
        location_captions=location_captions,
        short_captions=short_captions,
        instagram_caption=ig_caption,
        hashtags=hashtags,
    )

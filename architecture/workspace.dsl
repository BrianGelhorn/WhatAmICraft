workspace "WhatAmICraft" "Quiz production" {
    model {
        admin = person "Admin" "Editorial lead"
        wac = softwareSystem "WhatAmICraft" "Produces quizzes, coordinates reviews and publishes approved videos."
        tg = softwareSystem "Telegram" "Review channel"
        oc = softwareSystem "OpenClaw" "Editorial automation"
        voice = softwareSystem "ElevenLabs" "Narration by Alex"
        yt = softwareSystem "YouTube" "Shorts"
        meta = softwareSystem "Meta" "Instagram y Facebook"
        z = softwareSystem "Zernio" "TikTok delivery"
        tt = softwareSystem "TikTok" "Short videos"
        admin -> wac "Uses Studio"
        admin -> tg "Approves or requests edits"
        tg -> wac "Relays decisions"
        wac -> tg "Sends previews"
        oc -> wac "Starts production"
        wac -> voice "Requests narration"
        wac -> yt "Publishes Shorts"
        wac -> meta "Publishes Reels"
        wac -> z "Submits videos"
        z -> tt "Handles delivery"
    }
    views {
        systemContext wac "C1" {
            include *
            include tt
            autoLayout tb
        }
    }
}

workspace "WhatAmICraft" "Quiz production" {
    model {
        admin = person "Admin" "Editorial lead"
        wac = softwareSystem "WhatAmICraft" "Produces quizzes, coordinates reviews and publishes approved videos." {
            job = container "Production job" "Prepare and stage videos" "Python CLI"
            renderer = container "Render worker" "Compose video and audio" "Python + FFmpeg"
            files = container "Media files" "Videos, takes and reviews" "Filesystem" "Store"
            bot = container "Telegram bot" "Review, edits and approval" "Python"
            studio = container "Studio" "Manage and publish" "Python + HTTP"
            db = container "Publishing DB" "Posts, slots and metrics" "SQLite" "Store"
            agentJobs = container "Agent jobs" "Queue, quota, job state" "Python module + SQLite"
        }
        tg = softwareSystem "Telegram" "Review channel" "External"
        oc = softwareSystem "OpenClaw" "Editorial automation" "External"
        voice = softwareSystem "ElevenLabs" "Narration by Alex" "External"
        yt = softwareSystem "YouTube" "Shorts" "External"
        meta = softwareSystem "Meta" "Instagram and Facebook" "External"
        z = softwareSystem "Zernio" "TikTok delivery" "External"
        tt = softwareSystem "TikTok" "Short videos" "External"
        admin -> wac "Uses Studio"
        admin -> tg "Approves or requests edits"
        tg -> wac "Relays decisions"
        wac -> tg "Sends previews"
        oc -> wac "Starts production"
        wac -> oc "Requests edits"
        wac -> voice "Requests narration"
        wac -> yt "Publishes Shorts"
        wac -> meta "Publishes Reels"
        wac -> z "Submits videos"
        z -> tt "Handles delivery"

        oc -> job "Starts job"
        job -> voice "Requests takes"
        job -> renderer "Runs via SSH"
        job -> files "Stages video"
        job -> agentJobs "Queues copy jobs"
        bot -> tg "Sends previews"
        tg -> bot "Relays feedback"
        bot -> files "Records reviews"
        bot -> agentJobs "Queues edit jobs"
        agentJobs -> oc "Runs agent turns"
        oc -> files "Stages revision"
        bot -> db "Schedules posts"
        admin -> studio "Uses web UI"
        studio -> files "Reads media"
        studio -> db "Updates posts"
        studio -> yt "Uploads Shorts"
        studio -> meta "Posts Reels"
        studio -> z "Submits for TikTok"
    }
    views {
        properties {
            "structurizr.introduction" "false"
        }
        systemContext wac "C1" "WhatAmICraft system context" {
            include *
            include tt
        }
        container wac "C2" "WhatAmICraft containers" {
            include *
        }
        styles {
            element "Person" {
                shape Person
                width 360
                height 300
                background #915700
                color #ffffff
                fontSize 28
            }
            element "Software System" {
                shape RoundedBox
                width 420
                height 210
                background #006d60
                color #ffffff
                fontSize 28
            }
            element "Container" {
                shape RoundedBox
                width 420
                height 210
                background #006d60
                color #ffffff
                fontSize 28
            }
            element "Store" {
                shape Cylinder
                width 420
                height 210
                background #2e5688
                color #ffffff
                fontSize 28
            }
            element "External" {
                shape RoundedBox
                width 420
                height 210
                background #eef3f5
                color #112d37
                stroke #99afb7
                fontSize 28
            }
            relationship "Relationship" {
                color #456473
                dashed false
                routing Orthogonal
                thickness 3
                fontSize 24
            }
        }
    }
}

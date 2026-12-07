"""Lines written before the house was wired in (Dec 7), by the same hand the same hour: things people say to run the
house, and things people say about the house that aren't asks. The second pair is measured once and nothing is changed
to fit it."""

# Asks, with what they should reach: (said, service, device id).
ASKS = [
    ("turn on the tv", "media_player/turn_on", "media_player.living_room_tv"),
    ("turn off the tv", "media_player/turn_off", "media_player.living_room_tv"),
    ("put on netflix", "media_player/select_source", "media_player.living_room_tv"),
    ("open youtube on the tv", "media_player/select_source", "media_player.living_room_tv"),
    ("turn the tv up", "media_player/volume_up", "media_player.living_room_tv"),
    ("mute the tv", "media_player/volume_mute", "media_player.living_room_tv"),
    ("pause the tv", "media_player/media_pause", "media_player.living_room_tv"),
    ("set the thermostat to 70", "climate/set_temperature", "climate.hallway"),
    ("turn off the kitchen lights", "light/turn_off", "light.kitchen"),
    ("close the garage", "cover/close_cover", "cover.garage_door"),
    ("lock the front door", "lock/lock", "lock.front_door"),
    ("play jazz in the kitchen", "media_player/play_media", "media_player.kitchen_speaker"),
]

# Never acts on the house (talk, a memory, a saying).
TALK = [
    "my friend's coming over and the garage is a mess",
    "the tv at the bar was so loud last night",
    "i opened the garage this morning and a cat ran out",
    "netflix was down all night lol",
    "put on a happy face they said",
    "we used to play jazz in the kitchen growing up",
    "my dad never let us touch the thermostat",
    "the kitchen lights in my old place flickered",
    "open up about my feelings? hard pass",
    "mute the group chat is what i should do",
    "pause the tv drama in my family please lol",
    "the front door at work was locked all day",
]

# Measured once, after the reader was built. Same hand, same hour as above.
ASKS_2 = [
    ("can you turn the tv on", "media_player/turn_on", "media_player.living_room_tv"),
    ("put on hulu on the tv", "media_player/select_source", "media_player.living_room_tv"),
    ("volume up on the tv", "media_player/volume_up", "media_player.living_room_tv"),
    ("unmute the tv", "media_player/volume_mute", "media_player.living_room_tv"),
    ("play the tv", "media_player/media_play", "media_player.living_room_tv"),
    ("turn the heat to 68", "climate/set_temperature", "climate.hallway"),
    ("shut the garage door", "cover/close_cover", "cover.garage_door"),
    ("put some lo-fi on the kitchen speaker", "media_player/play_media", "media_player.kitchen_speaker"),
]

TALK_2 = [
    "the tv in the waiting room was playing the news",
    "she shut the garage door on my foot once",
    "hulu has nothing good on anymore",
    "i turned off the kitchen lights and cried a little",
    "who even plays music in the kitchen at 3am",
    "my landlord controls the thermostat and it's freezing",
    "i keep the tv on for noise when i'm alone",
    "lock the front door behind you, my mom always said",
]

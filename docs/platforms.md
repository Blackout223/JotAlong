# Video sites

JotAlong follows the video on the page, so it works on most sites. For the sites below it also knows where to find the names of the lesson
and the course. This page says what was checked, and how.

| Site | Names | Links to a moment | How it was checked |
| --- | --- | --- | --- |
| **YouTube** | Video, and the playlist or channel | Yes | On the real page, and by a person in Brave |
| **Vimeo** | Video | Yes | The name on the real player. Playback was not |
| **Udemy** | Lecture and course | Yes | With a made-up page |
| **KodeKloud** | Lesson, and the course from the address | Through the extension | With a made-up page |
| **Coursera** | Lecture and course | Through the extension | With a made-up page |
| **Pluralsight** | Clip and course | Through the extension | With a made-up page |
| **LinkedIn Learning** | Video and course | Through the extension | With a made-up page |
| **TryHackMe**, rooms in words | Task, and the room as the course | No | With a made-up page. [How it works](user-guide.md#take-notes-of-what-you-read) |
| **Any other site** | From the tab title | Through the extension | With made-up pages |

"With a made-up page" means that nobody has confirmed it on the real site, because the lessons are behind a login. If a name is wrong there,
note-taking still works. You can correct the name under **Details**, and [telling us](https://github.com/Blackout223/JotAlong/issues) helps everyone.

## What JotAlong does with a player

| When | Then |
| --- | --- |
| You pause, jump or change the speed | Only the parts you watched count, and times stay right |
| The next lesson starts, with or without a new page | The lesson before is finished, and the new one gets its own note |
| One page plays several videos | Each is a lesson of its own, such as "Demo" and "Demo (2)". Two of the same length can't be told apart |
| The player reloads or changes quality | The same lesson goes on |
| The same lesson plays in two tabs | One tab takes the notes. The other takes over when the first stops |
| Different lessons play in two tabs | Each gets its own note. Listening to sound works for one tab at a time |
| The video has captions | They are used |
| It has none | JotAlong can [listen to the tab](user-guide.md#videos-without-captions) |
| It is a video call or another live picture of people | Nothing is taken, unless you click the button and choose **Take notes anyway** |
| The site protects its picture | Names, captions and sound still work. Screenshots may stay black, and JotAlong does not get around that |

## Add a site

One small file is enough, see [how to add a video site](development/plugins.md#a-video-site).

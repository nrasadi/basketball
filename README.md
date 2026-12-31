# Basketball, in pencil

A ten-minute film about basketball, from the first basket in 1946 to 2026, drawn in red pencil on black.

[![Two players in red pencil on black. One dribbles past the other and scores.](film.gif)](https://asadi.io/basketball)

It plays behind the ball at the bottom of [asadi.io](https://asadi.io/basketball).

## How it plays

A single 1600x900 file would stall on a slow phone and waste data on a small screen. `make.py` therefore signs the film and cuts it for adaptive streaming (HLS).

- **Pieces of four seconds.** Each piece starts with a full picture, so the player can change the quality or jump at any of these points.
- **Four sizes in two codecs.** AV1 looks good at low rates but older devices cannot play it, so there is also H.264. The table shows the average rate in Mbit/s, with the sound.

| Height | AV1 | H.264 |
|---|---|---|
| 900 | 2.96 | 3.10 |
| 720 | 1.74 | 1.89 |
| 540 | 0.99 | 1.21 |
| 360 | 0.45 | 0.59 |

- **12 pictures a second.** The film has 12 drawings a second and the original file shows each one twice. I store each drawing once.
- **More bits for the dark.** Most of the film is thin red lines on black, where encoders tend to leave blocks and bands. AV1 is stored in 10 bits, and both encoders are told to spend more on dark and flat areas.
- **One sound track.** It is separate from the picture, so the music goes on when the size changes.

The player is part of [my website](https://github.com/nrasadi/nrasadi.github.io/blob/main/scripts/theatre.js).

- The page loads no video before you click the ball. The player script loads when you reach for it.
- The film loads behind the curtain, while it is still closed.
- Safari plays HLS by itself. Other browsers use [hls.js](https://github.com/video-dev/hls.js), and get AV1 if they report that they can play it smoothly.
- The first size follows from the speed measured earlier in the visit, or from what the browser knows about the connection. After that, hls.js measures each piece. It never picks a size far larger than the screen needs, and it stays small when data saving is on.

The film itself is too large for this repo. It is in object storage (Cloudflare R2).

To cut a film again, you need ffmpeg on a Mac (the sound uses Apple's AAC encoder):

```
python make.py sign film.mp4 signed.mkv
python make.py cut signed.mkv film
```

## Credits

I drew the pictures with code, over old game footage, which belongs to its owners. This is a fan's film. It makes no money and has nothing to do with the NBA. If something of yours is in it and you want it out, please write to me.

The music is written for the film. It contains samples from [Sonatina Symphonic Orchestra](https://github.com/peastman/sso) by Mattias Westlund, [Creative Commons Sampling Plus 1.0](https://creativecommons.org/licenses/sampling+/1.0/).

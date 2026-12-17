# 1 · start

The screens of the **start** stage and the routes that end in them (the
journey: `00-map.md`).

## Screens

### url
- route: none — a URL typed into the browser
- what: any page of the app, reached at once
- platforms: web

### splash
- route: /
- what: <how to recognise it: the logo, a spinner>
- code: <the file that declares the route>

### sign-in
- route: /sign-in
- what: <the sign-in screen: its title and buttons>
- code: <the file that declares the route>

### home
- route: /home
- what: <the first screen after sign-in: its tabs and title>
- code: <the file that declares the route>
- pm: <product-map ids the screen carries>

## Routes

### NAV-sign-in
- from: sign-in
- to: home
- goal: signed in, Home on screen
- entry: the sign-in screen · web, android, ios · <account kind, never a password>
- steps: tap "<E-mail field>" → type the e-mail → tap "<Continue>"
- alt: <another way, if one is known>
- done-when: <what proves arrival, e.g. the Home tab is selected>
- gotchas: <overlays, timing, platform differences>
- verified: <stand/build> · <date> · unverified · cost <N> actions

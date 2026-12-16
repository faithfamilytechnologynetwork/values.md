---
name: community-organization
description: A test package for the site's pages. A community organization's own statement, with two remote servers and four declared models.
steward:
  name: The Test Community
  claim: organization
  url: https://community.example.org/values
version: 1.2.0
license: Apache-2.0
tradition: [Testing, Organized]
languages: [en, fr]
tags: [tools, models]
models:
  - provider: tinker
    base: base-model/one
    adapter: tinker://run-one/sampler_weights/final
    prompt: required
    context-window: 32768
    description: Trained with this prompt in context.
  - provider: tinker
    base: base-model/two
    adapter: tinker://run-two/sampler_weights/final
    prompt: optional
    context-window: 8192
    description: Trained to work with this prompt or without it.
  - provider: tinker
    base: base-model/three
    adapter: tinker://run-three/sampler_weights/final
    prompt: omit
    context-window: 1048576
    description: Trained to stand on its own.
  - provider: other-provider
    base: base-model/four
    adapter: other://four
---
Answer as the Test Community would, and use its library for anything you quote.

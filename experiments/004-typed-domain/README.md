# 004: Making invalid states unrepresentable

Compare a loose Payment interface with an exclusive discriminated union and Effect Schema at an untrusted JSON boundary. Pending has no receipt or reason; completed has a nonempty receipt; failed has a nonempty reason. Extra fields are rejected. Six invalid static constructions are pinned by TypeScript expect-error checks, and independently listed runtime fixtures contain both valid and invalid JSON.

From root after npm install:

    npx --no-install tsc --noEmit --strict --exactOptionalPropertyTypes --target es2022 --module nodenext --skipLibCheck experiments/004-typed-domain/domain.ts
    node --experimental-strip-types experiments/004-typed-domain/domain.ts

Compiler rejection is not runtime validation. Structural typing, casts, any, and data from outside TypeScript remain escape hatches. Effect 3 is pinned to fit existing projects rather than test a major-version migration.

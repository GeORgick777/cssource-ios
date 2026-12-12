# ADR 0005: минимальный Phase 3 AppSystem bootstrap

## Решение

Первый Phase 3 runtime boundary строится вокруг реального upstream
`CAppSystemGroup`, `vstdlib` CVar interface, `filesystem_stdio` и UIKit
Objective-C++ host. Статическая интеграция выбирается для текущего gate, чтобы
все executable components входили в signed application и чтобы не загружать
executable modules из импортированного GameData.

## Причины

- upstream `CAppSystemGroup` уже определяет порядок `Create`, `Connect`,
  `PreInit`, `Init`, reverse shutdown и failure stages;
- pinned tree содержит iOS branches в `filesystem_init.cpp` для
  `APP_LIB_PATH` и `VALVE_GAME_PATH`;
- Phase 2 уже доказала требуемый Tier0/Tier1/vstdlib archive boundary;
- renderer, audio и gameplay имеют самостоятельные platform dependencies и не
  должны скрываться внутри первого filesystem bootstrap.
- диагностические `Msg()` и Apple `os_log` markers добавляются отдельным
  детерминированным patcher’ом, чтобы CI сохранял фактические lifecycle stage
  transitions в Simulator unified log.

## Последствия

- Compile/archive/link и app build проверяются отдельными CI gates;
- выбранный bootstrap boundary и controlled Simulator lifecycle подтверждены run
  `48989373764`; physical-device runtime остаётся отдельным gate;
- `GameData` остаётся внешним пользовательским содержимым;
- полноценный `CEngineAPI` и gameplay runtime остаются последующими gates;
- failure stage и last error должны быть видны host diagnostics.

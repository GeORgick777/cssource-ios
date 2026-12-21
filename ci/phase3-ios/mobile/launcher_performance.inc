// SPDX-License-Identifier: Apache-2.0
// Accept `perf ...` alone or after ordinary launch arguments separated by a
// semicolon. Only known monitoring commands are translated into Source argv.
static NSArray *CSSourceLauncherArguments(NSString *text)
{
    NSCharacterSet *whitespace = [NSCharacterSet whitespaceAndNewlineCharacterSet];
    NSArray *sections = [text componentsSeparatedByString:@";"];
    NSMutableArray *result = [NSMutableArray array];
    for (NSUInteger index = 0; index < [sections count]; ++index) {
        NSMutableArray *words = [NSMutableArray array];
        for (NSString *word in [sections[index] componentsSeparatedByCharactersInSet:whitespace]) {
            if ([word length])
                [words addObject:word];
        }
        if (![words count])
            continue;
        if (![[words firstObject] isEqualToString:@"perf"]) {
            if (index == 0)
                [result addObjectsFromArray:words];
            continue;
        }
        NSString *action = [words count] > 1 ? words[1] : @"status";
        BOOL display = [action isEqualToString:@"overlay"] || [action isEqualToString:@"graphs"];
        BOOL simple = [action isEqualToString:@"on"] || [action isEqualToString:@"off"] ||
                      [action isEqualToString:@"status"] || [action isEqualToString:@"reset"];
        if ((display || simple) && [words count] <= 2) {
            [result addObject:[@"-cssource-perf-command=" stringByAppendingString:action]];
        } else if (display && [words count] == 3 &&
                   ([words[2] isEqualToString:@"on"] || [words[2] isEqualToString:@"off"])) {
            [result addObject:[NSString stringWithFormat:@"-cssource-perf-command=%@,%@", action, words[2]]];
        } else {
            NSLog(@"Usage: perf on|off|status|reset|overlay [on|off]|graphs [on|off]");
        }
    }
    return result;
}

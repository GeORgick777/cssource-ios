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
        NSString *action = [words count] > 1 ? words[1] : @"help";
        NSCharacterSet *invalid = [[NSCharacterSet alphanumericCharacterSet] invertedSet];
        if ([words count] > 3 || [action length] > 20 || [action rangeOfCharacterFromSet:invalid].location != NSNotFound) {
            NSLog(@"Usage: perf [action] [value]; see perf help in the Source console");
        } else if ([words count] <= 2) {
            [result addObject:[@"-cssource-perf-command=" stringByAppendingString:action]];
        } else if ([words[2] length] <= 20 && [words[2] rangeOfCharacterFromSet:invalid].location == NSNotFound) {
            [result addObject:[NSString stringWithFormat:@"-cssource-perf-command=%@,%@", action, words[2]]];
        } else {
            NSLog(@"Invalid perf argument; see perf help in the Source console");
        }
    }
    return result;
}

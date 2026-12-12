#import "AppDelegate.h"

#import "EngineHost.h"

#import <dispatch/dispatch.h>

@implementation AppDelegate

- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions
{
    (void)application;
    (void)launchOptions;
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *viewController = [[UIViewController alloc] init];
    viewController.view.backgroundColor = UIColor.blackColor;
    self.window.rootViewController = viewController;
    [self.window makeKeyAndVisible];
    NSLog(@"IOS_HOST_STARTED");
    return YES;
}

- (void)applicationDidBecomeActive:(UIApplication *)application
{
    (void)application;
    NSString *gameDataPath = [NSSearchPathForDirectoriesInDomains(NSApplicationSupportDirectory,
                                                                   NSUserDomainMask,
                                                                   YES) firstObject];
    gameDataPath = [gameDataPath stringByAppendingPathComponent:@"GameData/CounterStrikeSource"];
    [[NSFileManager defaultManager] createDirectoryAtPath:gameDataPath
                              withIntermediateDirectories:YES
                                               attributes:nil
                                                    error:nil];

    if (!CSSEngineHostStart(gameDataPath.fileSystemRepresentation)) {
        NSLog(@"SOURCE_BOOTSTRAP_FAILED: %s", CSSEngineHostLastError());
    } else {
        NSLog(@"SOURCE_BOOTSTRAP_HOST_RETURNED_OK");
        if ([[NSProcessInfo processInfo].arguments containsObject:@"--cssource-bootstrap-smoke-test"]) {
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 2 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{
                CSSEngineHostStop();
                NSLog(@"SOURCE_SHUTDOWN_HOST_RETURNED");
            });
        }
    }
}

- (void)applicationWillResignActive:(UIApplication *)application
{
    (void)application;
    CSSEngineHostStop();
    NSLog(@"SOURCE_SHUTDOWN_HOST_RETURNED");
}

@end

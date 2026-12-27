/**
 * Check for and install updates.
 */

import chalk from "@oh-my-pi/pi-utils/chalk";
import { Command, Flags } from "@oh-my-pi/pi-utils/cli";
import { updateHelp as commandHelp } from "../cli/command-help";
import * as pluginCli from "../cli/plugin-cli";
import * as updateCli from "../cli/update-cli";
import { CliUsageError } from "../cli/usage-error";
import { initTheme } from "../ui/theme/service";

export default class Update extends Command {
	static description = commandHelp.description;
	static flags = {
		force: Flags.boolean({ char: "f", description: "Force update", default: false }),
		check: Flags.boolean({ char: "c", description: "Check for updates without installing", default: false }),
		plugins: Flags.boolean({ char: "l", description: "Update installed plugins", default: false }),
		nightly: Flags.boolean({ description: "Switch to the nightly channel and update", default: false }),
		rollback: Flags.boolean({
			description: "Restore the previous OMP-X binary and disable auto-update",
			default: false,
		}),
		stable: Flags.boolean({ description: "Switch back to the stable channel", default: false }),
	};

	static examples = ["ompx update", "ompx update --check", "ompx update --nightly", "ompx update --rollback"];

	async run(): Promise<void> {
		const { flags } = await this.parse(Update);
		initTheme();
		if (flags.nightly && flags.stable) throw new CliUsageError("--nightly and --stable are mutually exclusive");
		if (flags.rollback && (flags.nightly || flags.stable || flags.plugins || flags.check || flags.force)) {
			throw new CliUsageError("Use --rollback on its own");
		}
		if (flags.plugins) {
			await pluginCli.runPluginCommand({ action: "upgrade", args: [], flags: flags.check ? { dryRun: true } : {} });
		} else {
			try {
				await updateCli.runUpdateCommand({
					force: flags.force,
					check: flags.check,
					channel: flags.nightly ? "canary" : flags.stable ? "stable" : undefined,
					rollback: flags.rollback,
				});
			} catch (err) {
				console.error(chalk.red(err instanceof Error ? err.message : String(err)));
				process.exit(1);
			}
		}
	}
}

export declare const schemasDir: string;
export declare const generatedDir: string;
export declare function generate(
  outDir?: string,
): Promise<Array<{ module: string; type: string }>>;

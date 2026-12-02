import { getMembership, publicUser, requireUser } from "@/lib/auth";
import { errorResponse, ok } from "@/lib/http";

export async function GET() {
  try {
    const user = await requireUser();
    const membership = await getMembership(user.id);
    return ok({ user: publicUser(user), membership });
  } catch (error) {
    return errorResponse(error);
  }
}